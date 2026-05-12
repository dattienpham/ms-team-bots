"""Tests for BR-13 personal data hard-block gate."""
import pytest
from policybot.personal_data_detector import is_personal_data_question


class TestIsPersonalDataQuestion:
    def test_own_salary_questions(self):
        assert is_personal_data_question("Lương của tôi tháng này bao nhiêu?") is True
        assert is_personal_data_question("lương cá nhân của tôi") is True

    def test_own_leave_balance(self):
        assert is_personal_data_question("Tôi còn bao nhiêu ngày phép?") is True
        assert is_personal_data_question("Phép của tôi còn lại bao nhiêu") is True

    def test_own_insurance_and_contract(self):
        assert is_personal_data_question("BHXH của tôi đóng được mấy tháng") is True
        assert is_personal_data_question("Hợp đồng của tôi hết hạn khi nào") is True

    def test_general_policy_questions_pass_through(self):
        assert is_personal_data_question("Quy định nghỉ phép thường niên") is False
        assert is_personal_data_question("Mức lương Junior là bao nhiêu") is False
        assert is_personal_data_question("Công ty đóng BHXH thế nào") is False

    def test_case_insensitive_and_no_diacritic(self):
        assert is_personal_data_question("LƯƠNG CỦA TÔI") is True
        assert is_personal_data_question("luong cua toi") is True

    def test_empty_and_whitespace_return_false(self):
        assert is_personal_data_question("") is False
        assert is_personal_data_question("   ") is False
