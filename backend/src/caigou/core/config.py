from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


PRODUCTION_ENVIRONMENTS = frozenset({"prod", "production"})
LOCAL_ENVIRONMENTS = frozenset({"local", "test"})
SUPPORTED_AUTH_PROVIDERS = frozenset({"local", "dex", "oidc"})
SUPPORTED_TOKEN_KINDS = frozenset({"id_token", "access_token_jwt"})
# SPEC-02 只允许 RS256；``none`` 与 HS* 永远不在白名单内。
ALLOWED_JWT_ALGORITHMS = frozenset({"RS256"})

# 明显属于示例/开发用途的值，生产环境必须拒绝。
EXAMPLE_SECRETS = frozenset(
    {
        "secret",
        "changeme",
        "change-me",
        "change_me",
        "password",
        "dev-secret",
        "local-secret",
        "test-secret",
        "your-secret",
        "caigou-secret",
    }
)
EXAMPLE_VALUE_MARKERS = (
    "example.com",
    "example.org",
    "example.net",
    "localhost",
    "127.0.0.1",
    "changeme",
    "change-me",
    "change_me",
    "your-",
    "<",
    ">",
)


class AuthConfigurationError(ValueError):
    """认证配置不满足启动守卫要求。"""


def is_production(environment: str) -> bool:
    return environment.strip().lower() in PRODUCTION_ENVIRONMENTS


def normalize_issuer(value: str) -> str:
    """去除 issuer 末尾斜杠；比较时双方都必须先规范化。"""

    return value.strip().rstrip("/")


def _looks_like_example(value: str) -> bool:
    lowered = value.strip().lower()
    if not lowered:
        return True
    if lowered in EXAMPLE_SECRETS:
        return True
    return any(marker in lowered for marker in EXAMPLE_VALUE_MARKERS)


def _is_example_secret(value: str) -> bool:
    lowered = value.strip().lower()
    if not lowered or lowered in EXAMPLE_SECRETS:
        return True
    return any(
        marker in lowered
        for marker in ("example", "changeme", "change-me", "change_me", "password")
    )


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env",),
        env_prefix="CAIGOU_",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "采购系统 MVP"
    app_version: str = "0.1.0"
    environment: str = "local"
    debug: bool = False
    log_level: str = "INFO"
    database_url: str = "postgresql+asyncpg://caigou:caigou@localhost:5432/caigou"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])

    s3_endpoint_url: str = "http://localhost:9000"
    s3_bucket: str = "caigou-attachments"
    s3_region: str = "us-east-1"
    s3_access_key_id: str = ""
    s3_secret_access_key: str = ""
    attachment_upload_url_ttl_seconds: int = 900
    attachment_download_url_ttl_seconds: int = 300
    attachment_max_upload_bytes: int = 52_428_800
    file_scanner: str = "structural"
    audit_query_default_limit: int = 50
    audit_query_max_limit: int = 200
    audit_export_max_rows: int = 10_000

    auth_provider: str = "local"
    auth_token_kind: str | None = None
    oidc_issuer: str = ""
    oidc_audience: str = ""
    oidc_jwks_url: str = ""
    oidc_discovery_url: str = ""
    oidc_algorithms: list[str] = Field(default_factory=lambda: ["RS256"])
    jwks_cache_ttl_seconds: int = 300
    auth_clock_skew_seconds: int = 60
    # 可信反向代理层数；0 表示直接使用连接地址，>0 时按 X-Forwarded-For 回退。
    trusted_proxy_count: int = 0
    local_jwt_secret: str = ""

    @property
    def is_production(self) -> bool:
        return is_production(self.environment)

    @property
    def provider_name(self) -> str:
        return self.auth_provider.strip().lower()

    @property
    def resolved_token_kind(self) -> str:
        if self.auth_token_kind:
            return self.auth_token_kind.strip().lower()
        if self.provider_name == "dex":
            return "id_token"
        return "access_token_jwt"

    def validate_audit_settings(self) -> None:
        if self.audit_query_default_limit <= 0:
            raise AuthConfigurationError("CAIGOU_AUDIT_QUERY_DEFAULT_LIMIT 必须大于 0")
        if self.audit_query_max_limit <= 0:
            raise AuthConfigurationError("CAIGOU_AUDIT_QUERY_MAX_LIMIT 必须大于 0")
        if self.audit_query_default_limit > self.audit_query_max_limit:
            raise AuthConfigurationError(
                "CAIGOU_AUDIT_QUERY_DEFAULT_LIMIT 不能大于 CAIGOU_AUDIT_QUERY_MAX_LIMIT"
            )
        if self.audit_export_max_rows <= 0:
            raise AuthConfigurationError("CAIGOU_AUDIT_EXPORT_MAX_ROWS 必须大于 0")

    def validate_attachment_settings(self) -> None:
        if self.file_scanner not in {"structural", "external"}:
            raise AuthConfigurationError(
                f"CAIGOU_FILE_SCANNER 必须是 structural 或 external，当前为 {self.file_scanner!r}"
            )
        if is_production(self.environment) and self.file_scanner != "external":
            raise AuthConfigurationError(
                "生产环境必须配置 CAIGOU_FILE_SCANNER=external 并接入真实扫描引擎"
            )
        if self.attachment_upload_url_ttl_seconds <= 0:
            raise AuthConfigurationError(
                "CAIGOU_ATTACHMENT_UPLOAD_URL_TTL_SECONDS 必须大于 0"
            )
        if self.attachment_download_url_ttl_seconds <= 0:
            raise AuthConfigurationError(
                "CAIGOU_ATTACHMENT_DOWNLOAD_URL_TTL_SECONDS 必须大于 0"
            )
        if self.attachment_max_upload_bytes <= 0:
            raise AuthConfigurationError(
                "CAIGOU_ATTACHMENT_MAX_UPLOAD_BYTES 必须大于 0"
            )

    def validate_auth_settings(self) -> None:
        """启动守卫：错误配置必须让应用启动失败，不得降级跳过。"""

        environment = self.environment.strip().lower()
        provider = self.provider_name
        token_kind = self.resolved_token_kind

        if provider not in SUPPORTED_AUTH_PROVIDERS:
            raise AuthConfigurationError(
                f"CAIGOU_AUTH_PROVIDER 必须是 {sorted(SUPPORTED_AUTH_PROVIDERS)} 之一，"
                f"当前为 {self.auth_provider!r}"
            )
        if token_kind not in SUPPORTED_TOKEN_KINDS:
            raise AuthConfigurationError(
                "CAIGOU_AUTH_TOKEN_KIND 必须是 id_token 或 access_token_jwt；"
                f"当前为 {self.auth_token_kind!r}（userinfo 尚未实现）"
            )
        if self.jwks_cache_ttl_seconds <= 0:
            raise AuthConfigurationError("CAIGOU_JWKS_CACHE_TTL_SECONDS 必须大于 0")
        if self.auth_clock_skew_seconds < 0:
            raise AuthConfigurationError("CAIGOU_AUTH_CLOCK_SKEW_SECONDS 不能为负数")
        if self.trusted_proxy_count < 0:
            raise AuthConfigurationError("CAIGOU_TRUSTED_PROXY_COUNT 不能为负数")

        if environment in PRODUCTION_ENVIRONMENTS:
            self._validate_production(provider)
        elif environment in LOCAL_ENVIRONMENTS:
            self._validate_local(provider, token_kind)
        else:
            # 非生产、非本地环境（例如 staging）按 dex 允许，但不得使用 local provider。
            if provider == "local":
                raise AuthConfigurationError(
                    "local provider 只允许 CAIGOU_ENVIRONMENT=local/test"
                )

        if provider in {"dex", "oidc"}:
            self._validate_jwt_provider(provider, token_kind)

    def _validate_production(self, provider: str) -> None:
        if provider != "oidc":
            raise AuthConfigurationError(
                f"生产环境只允许 CAIGOU_AUTH_PROVIDER=oidc，当前为 {provider!r}"
            )
        if self.debug:
            raise AuthConfigurationError("生产环境禁止 CAIGOU_DEBUG=true")
        if _looks_like_example(self.oidc_issuer):
            raise AuthConfigurationError("生产环境 CAIGOU_OIDC_ISSUER 不得为空或示例值")
        if _looks_like_example(self.oidc_audience):
            raise AuthConfigurationError("生产环境 CAIGOU_OIDC_AUDIENCE 不得为空或示例值")
        if self.local_jwt_secret and _is_example_secret(self.local_jwt_secret):
            raise AuthConfigurationError("生产环境禁止默认或示例 CAIGOU_LOCAL_JWT_SECRET")

    def _validate_local(self, provider: str, token_kind: str) -> None:
        if provider != "local":
            # dex/oidc 允许在 local/test 环境运行，由通用 JWT 校验继续检查参数。
            return
        if _is_example_secret(self.local_jwt_secret):
            raise AuthConfigurationError(
                "local provider 需要非空且非示例值的 CAIGOU_LOCAL_JWT_SECRET"
                "（仅限 local/test）"
            )
        if token_kind not in SUPPORTED_TOKEN_KINDS:
            raise AuthConfigurationError("local provider 的令牌类型配置非法")

    def _validate_jwt_provider(self, provider: str, token_kind: str) -> None:
        if not self.oidc_issuer.strip():
            raise AuthConfigurationError(
                f"{provider} provider 必须配置 CAIGOU_OIDC_ISSUER"
            )
        if not self.oidc_audience.strip():
            raise AuthConfigurationError(
                f"{provider} provider 必须配置 CAIGOU_OIDC_AUDIENCE"
            )
        if not self.oidc_jwks_url.strip() and not self.oidc_discovery_url.strip():
            raise AuthConfigurationError(
                f"{provider} provider 必须配置 CAIGOU_OIDC_JWKS_URL "
                "或 CAIGOU_OIDC_DISCOVERY_URL"
            )
        if provider == "dex" and token_kind != "id_token":
            raise AuthConfigurationError("dex provider 只接受 CAIGOU_AUTH_TOKEN_KIND=id_token")
        if provider == "oidc" and token_kind != "access_token_jwt":
            raise AuthConfigurationError(
                "oidc provider 只接受 CAIGOU_AUTH_TOKEN_KIND=access_token_jwt"
            )

        algorithms = [algorithm.strip() for algorithm in self.oidc_algorithms]
        if not algorithms or any(not algorithm for algorithm in algorithms):
            raise AuthConfigurationError("CAIGOU_OIDC_ALGORITHMS 不能为空")
        disallowed = sorted(set(algorithms).difference(ALLOWED_JWT_ALGORITHMS))
        if disallowed:
            raise AuthConfigurationError(
                "CAIGOU_OIDC_ALGORITHMS 只允许 RS256；禁止 none/HS* 及其他算法："
                + ", ".join(disallowed)
            )


def validate_auth_settings(settings: Settings) -> None:
    settings.validate_auth_settings()


@lru_cache
def get_settings() -> Settings:
    return Settings()
