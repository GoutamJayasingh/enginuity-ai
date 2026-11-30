
import pytest

from app.services.llm_tool_call_service import parse_tool_calls

from unittest.mock import MagicMock

from app.services.llm_tool_call_service import (
    build_assistant_tool_call_message,
)

from app.services.llm_tool_call_service import (
    build_tool_response_message,
)

def test_parse_valid_tool_call():
    tool_calls = [
        {
            "id": "call_123",
            "function": {
                "name": "get_project_details",
                "arguments": '{"project_id": 5}',
            },
        }
    ]

    result = parse_tool_calls(tool_calls)

    assert result == [
        {
            "id": "call_123",
            "name": "get_project_details",
            "arguments": {"project_id": 5},
        }
    ]


def test_parse_empty_tool_calls():
    assert parse_tool_calls([]) == []
    assert parse_tool_calls(None) == []


def test_reject_invalid_json_arguments():
    tool_calls = [
        {
            "id": "call_123",
            "function": {
                "name": "get_project_details",
                "arguments": "{invalid json}",
            },
        }
    ]

    with pytest.raises(ValueError):
        parse_tool_calls(tool_calls)


def test_reject_non_object_arguments():
    tool_calls = [
        {
            "id": "call_123",
            "function": {
                "name": "get_project_details",
                "arguments": '["invalid", "arguments"]',
            },
        }
    ]

    with pytest.raises(ValueError):
        parse_tool_calls(tool_calls)


def test_accept_dictionary_arguments():
    tool_calls = [
        {
            "id": "call_123",
            "function": {
                "name": "get_project_details",
                "arguments": {"project_id": 5},
            },
        }
    ]

    result = parse_tool_calls(tool_calls)

    assert result[0]["arguments"] == {"project_id": 5}


def test_build_assistant_tool_call_message():
    assistant_message = {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": "call_123",
                "type": "function",
                "function": {
                    "name": "get_project_details",
                    "arguments": '{"project_id": 5}',
                },
            }
        ],
    }

    result = build_assistant_tool_call_message(
        assistant_message
    )

    assert result["role"] == "assistant"
    assert result["content"] is None
    assert result["tool_calls"][0]["id"] == "call_123"
    assert (
        result["tool_calls"][0]["function"]["name"]
        == "get_project_details"
    )
    assert (
        result["tool_calls"][0]["function"]["arguments"]
        == '{"project_id": 5}'
    )


def test_build_assistant_message_without_tool_calls():
    assistant_message = {
        "role": "assistant",
        "content": "Here is your project summary.",
    }

    result = build_assistant_tool_call_message(
        assistant_message
    )

    assert result == {
        "role": "assistant",
        "content": "Here is your project summary.",
    }


def test_build_assistant_message_with_model_dump():
    assistant_message = MagicMock()

    assistant_message.model_dump.return_value = {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": "call_456",
                "type": "function",
                "function": {
                    "name": "get_all_projects",
                    "arguments": "{}",
                },
            }
        ],
    }

    result = build_assistant_tool_call_message(
        assistant_message
    )

    assert result["role"] == "assistant"
    assert result["tool_calls"][0]["id"] == "call_456"


import json


def test_build_tool_response_message():
    tool_result = {
        "project_id": 5,
        "project_name": "Enginuity-AI",
        "status": "Active",
    }

    result = build_tool_response_message(
        tool_call_id="call_123",
        tool_result=tool_result,
    )

    assert result["role"] == "tool"
    assert result["tool_call_id"] == "call_123"
    assert json.loads(result["content"]) == tool_result


def test_build_tool_response_with_model_dump():
    tool_result = MagicMock()

    tool_result.model_dump.return_value = {
        "status": "success",
        "message": "Project retrieved",
    }

    result = build_tool_response_message(
        tool_call_id="call_456",
        tool_result=tool_result,
    )

    assert result["role"] == "tool"
    assert result["tool_call_id"] == "call_456"
    assert json.loads(result["content"]) == {
        "status": "success",
        "message": "Project retrieved",
    }


def test_build_tool_response_with_primitive_result():
    result = build_tool_response_message(
        tool_call_id="call_789",
        tool_result="Operation completed",
    )

    assert json.loads(result["content"]) == {
        "result": "Operation completed"
    }


def test_reject_missing_tool_call_id():
    with pytest.raises(ValueError):
        build_tool_response_message(
            tool_call_id="",
            tool_result={"status": "success"},
        )

