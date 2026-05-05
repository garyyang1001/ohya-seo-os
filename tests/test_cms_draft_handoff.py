#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
from importlib.machinery import SourceFileLoader
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def load_script(name: str, relative_path: str):
    path = ROOT / relative_path
    loader = SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_cms_draft_prompt_uses_hermes_hmac_endpoint():
    pickup = load_script("seo_queue_pickup", "bin/seo-queue-pickup")
    prompt = pickup.build_prompt_for_task(
        {
            "id": "task-123",
            "type": "cms_draft",
            "slug": "ohya-seo-team-ai-native-case-study",
            "payload_post_id": "129",
            "input_summary": "write approved patch to Payload",
            "metadata": {
                "patch_plan_path": "/Users/garyyang/workspace/ohya/patch-plan.json",
                "approval_id": "8c062ef3-9710-4a22-8b68-51e408d9f4b1",
                "approval_action": "create_cms_draft",
            },
        }
    )

    assert "approval_id: 8c062ef3-9710-4a22-8b68-51e408d9f4b1" in prompt
    assert "approval_action: create_cms_draft" in prompt
    assert "/api/hermes/cms-draft-patch" in prompt
    assert "x-hermes-cms-signature" in prompt
    assert "/api/users/login" not in prompt
    assert "payload-admin.env" not in prompt


def test_fetch_pending_tasks_selects_payload_post_and_approved_gate():
    pickup = load_script("seo_queue_pickup_sql", "bin/seo-queue-pickup")
    captured = {}

    def fake_query_json(sql, params):
        captured["sql"] = sql
        captured["params"] = params
        return []

    original = pickup.seo_os_db.query_json
    pickup.seo_os_db.query_json = fake_query_json

    try:
        assert pickup.fetch_pending_tasks(3) == []
    finally:
        pickup.seo_os_db.query_json = original
    sql = captured["sql"]
    assert "t.payload_post_id" in sql
    assert "seo_os.approvals" in sql
    assert "approved" in sql
    assert "approval_id" in sql
    assert captured["params"] == [3]


def test_cms_approval_relay_persists_approval_context_in_task_metadata():
    relay = load_script("seo_approval_relay", "bin/seo-approval-relay")
    captured = {}

    def fake_query_json(sql, params):
        captured["sql"] = sql
        captured["params"] = params
        return [
            {
                "id": "task-123",
                "slug": "ohya-seo-team-ai-native-case-study",
                "type": "cms_draft",
            }
        ]

    original = relay.seo_os_db.query_json
    relay.seo_os_db.query_json = fake_query_json

    try:
        routed = relay._approve_cms_draft(
            "8c062ef3-9710-4a22-8b68-51e408d9f4b1",
            {
                "cms_task_id": "task-123",
                "payload_post_id": "129",
                "patch_plan_path": "/Users/garyyang/workspace/ohya/patch-plan.json",
            },
            None,
        )
    finally:
        relay.seo_os_db.query_json = original

    assert routed["ok"] is True
    assert "metadata =" in captured["sql"]
    assert "approval_id" in captured["sql"]
    assert "approval_action" in captured["sql"]
    assert captured["params"] == [
        "8c062ef3-9710-4a22-8b68-51e408d9f4b1",
        "create_cms_draft",
        "129",
        "task-123",
    ]


def test_executor_profile_documents_hmac_endpoint():
    files = [
        ROOT / "profiles/cms-draft-executor/SOUL.md",
        ROOT / "profiles/cms-draft-executor/skills/content/cms-draft-executor/SKILL.md",
    ]

    for path in files:
        text = path.read_text()
        assert "/api/hermes/cms-draft-patch" in text, path
        assert "HERMES_CMS_DRAFT_SECRET" in text, path
        assert "/api/users/login" not in text, path


if __name__ == "__main__":
    test_cms_draft_prompt_uses_hermes_hmac_endpoint()
    test_fetch_pending_tasks_selects_payload_post_and_approved_gate()
    test_cms_approval_relay_persists_approval_context_in_task_metadata()
    test_executor_profile_documents_hmac_endpoint()
    print("cms draft handoff tests passed")
