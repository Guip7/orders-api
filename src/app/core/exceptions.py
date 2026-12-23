class EmailAlreadyRegisteredError(Exception):
    """Já existe um usuário com este e-mail."""

    def __init__(self, email: str) -> None:
        super().__init__(f"email already registered: {email}")
        self.email = email


class InvalidTokenError(Exception):
    """Token malformado, com assinatura inválida ou do tipo errado."""


class TokenExpiredError(InvalidTokenError):
    """Token válido, porém expirado."""


class InvalidCredentialsError(Exception):
    """E-mail ou senha incorretos (a mensagem não diz qual dos dois)."""


class PermissionDeniedError(Exception):
    """Usuário autenticado, mas sem o papel necessário para a ação."""


class DuplicateSkuError(Exception):
    """SKU já usado por outro produto."""


class ProductNotFoundError(Exception):
    """Produto não encontrado."""


class InsufficientStockError(Exception):
    """A retirada ultrapassaria o saldo."""


class StockLimitError(Exception):
    """O saldo ultrapassaria a capacidade da coluna de estoque."""


class InvalidCursorError(Exception):
    """Marcador de página inválido."""
