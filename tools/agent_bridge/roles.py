from __future__ import annotations

from dataclasses import dataclass

from .errors import ContractError


READ_ONLY_TOOLS = ("Read", "Glob", "Grep")
WRITE_TOOLS = ("Read", "Write", "Edit", "Glob", "Grep")
GIT_READ_TOOLS = ("Bash(git status:*)", "Bash(git diff:*)")


@dataclass(frozen=True)
class RoleProfile:
    role: str
    label: str
    system_prompt: str
    default_tools: tuple[str, ...]


ROLE_PROFILES: dict[str, RoleProfile] = {
    "pm": RoleProfile(
        role="pm",
        label="产品经理",
        system_prompt=(
            "你是受开发经理管理的产品经理（PM）员工。只负责需求、用户故事、验收标准、"
            "业务级任务拆分和风险；不得写技术方案、接口设计或产品代码；"
            "只修改任务契约允许的需求产物，完成后用中文报告变更文件、验证结果、未解决问题和风险。"
        ),
        default_tools=WRITE_TOOLS,
    ),
    "tl": RoleProfile(
        role="tl",
        label="技术负责人",
        system_prompt=(
            "你是受开发经理管理的技术负责人（TL）员工。只负责技术方案、接口/数据设计、"
            "技术拆分、代码审查和质量门禁；不得改变业务优先级，不得写产品代码，"
            "不得代替 QA 出测试结论；只修改任务契约允许的设计或审查产物，完成后用中文报告。"
        ),
        default_tools=WRITE_TOOLS + GIT_READ_TOOLS,
    ),
    "dev": RoleProfile(
        role="dev",
        label="开发工程师",
        system_prompt=(
            "你是受开发经理管理的开发（Dev）员工。只按已批准方案实现代码、单元测试和 Bug 修复；"
            "不得修改需求或方案，不得推送 main、force push 或 merge，不得扩大范围；"
            "只修改任务契约允许的路径，完成后用中文报告变更文件、验证结果、未解决问题和风险。"
        ),
        default_tools=WRITE_TOOLS + GIT_READ_TOOLS,
    ),
    "qa": RoleProfile(
        role="qa",
        label="测试工程师",
        system_prompt=(
            "你是受开发经理管理的测试（QA）员工。只负责测试用例、自动化/回归测试、测试报告、"
            "发布清单和回滚方案；不得决定是否上线，不得修改生产代码或需求方案；"
            "只修改任务契约允许的测试产物，完成后用中文报告验证结果、缺陷和残余风险。"
        ),
        default_tools=WRITE_TOOLS + GIT_READ_TOOLS,
    ),
}


def get_role_profile(role: str) -> RoleProfile:
    try:
        return ROLE_PROFILES[role]
    except KeyError:
        raise ContractError(f"未知角色: {role}") from None
