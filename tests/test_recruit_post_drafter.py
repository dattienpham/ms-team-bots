"""Tests for post_drafter — LinkedIn post generation logic."""
import json
import pytest
from unittest.mock import AsyncMock, patch
from agents.recruitbot.post_drafter import (
    LinkedInPost,
    PostDraftResult,
    RECOMMENDED_SCHEDULE,
    _parse_posts_from_json,
    generate_posts,
)


class TestParsePosts:
    def test_parses_valid_json_array(self):
        raw = json.dumps([
            {"body": "We are hiring!", "hashtags": ["#NOIS", "#hiring"]},
            {"body": "Join our team.", "hashtags": ["#tech"]},
        ])
        posts = _parse_posts_from_json(raw)
        assert len(posts) == 2
        assert posts[0].body == "We are hiring!"
        assert posts[0].hashtags == ["#NOIS", "#hiring"]
        assert posts[1].body == "Join our team."

    def test_strips_markdown_fences(self):
        raw = "```json\n[{\"body\": \"Hello\", \"hashtags\": []}]\n```"
        posts = _parse_posts_from_json(raw)
        assert len(posts) == 1
        assert posts[0].body == "Hello"

    def test_skips_items_with_empty_body(self):
        raw = json.dumps([{"body": "", "hashtags": []}, {"body": "Real post", "hashtags": []}])
        posts = _parse_posts_from_json(raw)
        assert len(posts) == 1
        assert posts[0].body == "Real post"

    def test_invalid_json_raises(self):
        with pytest.raises(json.JSONDecodeError):
            _parse_posts_from_json("not json")


class TestCharCount:
    def test_char_count_property(self):
        post = LinkedInPost(body="hello", hashtags=[])
        assert post.char_count == 5


class TestRecommendedSchedule:
    def test_has_three_slots(self):
        assert len(RECOMMENDED_SCHEDULE) == 3

    def test_slots_have_all_fields(self):
        for slot in RECOMMENDED_SCHEDULE:
            assert slot.day
            assert slot.time_slot
            assert slot.reason


class TestGeneratePosts:
    @pytest.mark.asyncio
    async def test_calls_send_chat_and_returns_result(self):
        mock_response = json.dumps([
            {"body": "NOIS dang tuyen Senior Backend!", "hashtags": ["#NOIS"]},
        ])
        with patch("agents.recruitbot.post_drafter.send_chat", new=AsyncMock(return_value=mock_response)):
            result = await generate_posts("Senior Backend JD text", count=1)
        assert isinstance(result, PostDraftResult)
        assert len(result.posts) == 1
        assert result.posts[0].body == "NOIS dang tuyen Senior Backend!"
        assert len(result.schedule) == 1

    @pytest.mark.asyncio
    async def test_clamps_count_to_max_5(self):
        mock_response = json.dumps([{"body": f"Post {i}", "hashtags": []} for i in range(10)])
        with patch("agents.recruitbot.post_drafter.send_chat", new=AsyncMock(return_value=mock_response)):
            result = await generate_posts("JD text", count=99)
        assert len(result.posts) <= 5

    @pytest.mark.asyncio
    async def test_empty_jd_raises(self):
        with pytest.raises(ValueError, match="empty"):
            await generate_posts("   ", count=1)

    @pytest.mark.asyncio
    async def test_schedule_length_matches_count(self):
        mock_response = json.dumps([{"body": f"Post {i}", "hashtags": []} for i in range(3)])
        with patch("agents.recruitbot.post_drafter.send_chat", new=AsyncMock(return_value=mock_response)):
            result = await generate_posts("JD", count=3)
        assert len(result.schedule) == 3


class TestFormatPostReply:
    """Test the response formatter used in the bot."""

    @pytest.mark.asyncio
    async def test_format_includes_all_posts_and_schedule(self):
        from unittest.mock import AsyncMock, patch
        from agents.recruitbot.bot import _format_post_reply

        mock_resp = json.dumps([
            {"body": "Bai 1 content", "hashtags": ["#NOIS"]},
            {"body": "Bai 2 content", "hashtags": ["#hiring"]},
        ])
        with patch("agents.recruitbot.post_drafter.send_chat", new=AsyncMock(return_value=mock_resp)):
            result = await generate_posts("Senior Backend JD", count=2)

        formatted = _format_post_reply(result)
        assert "Bai 1" in formatted
        assert "Bai 2" in formatted
        assert "Lich dang bai" in formatted or "Lịch đăng bài" in formatted
        assert "Thu 3" in formatted or "Thứ 3" in formatted
        assert "Thu 4" in formatted or "Thứ 4" in formatted
