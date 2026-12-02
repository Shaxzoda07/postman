"""initial schema

Revision ID: 0001
Revises:
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

ORDER_STATUS = ("new", "preparing", "assigned", "accepted", "in_transit", "delivered", "cancelled")
ENUMS = {
    "role": ("admin", "courier"),
    "order_status": ORDER_STATUS,
    "assignment_status": ("pending", "accepted", "rejected", "completed", "cancelled"),
}


def enum(name: str):
    """PostgreSQL'da tur oldindan bir marta yaratiladi, ustunlar uni qayta yaratmaydi."""
    values = ENUMS[name]
    if op.get_bind().dialect.name == "postgresql":
        return postgresql.ENUM(*values, name=name, create_type=False)
    return sa.Enum(*values, name=name)


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for name, values in ENUMS.items():
            postgresql.ENUM(*values, name=name).create(bind, checkfirst=True)

    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", enum("role"), nullable=False),
        sa.Column("telegram_id", sa.BigInteger, nullable=True),
        sa.Column("phone", sa.String(32), nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_role", "users", ["role"])
    op.create_index("ix_users_telegram_id", "users", ["telegram_id"], unique=True)

    op.create_table(
        "orders",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("tracking_number", sa.String(20), nullable=False),
        sa.Column("customer_name", sa.String(120), nullable=False),
        sa.Column("customer_phone", sa.String(32), nullable=False),
        sa.Column("customer_telegram_id", sa.BigInteger, nullable=True),
        sa.Column("delivery_address", sa.String(300), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("status", enum("order_status"), nullable=False),
        sa.Column("courier_id", sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("estimated_delivery", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_orders_tracking_number", "orders", ["tracking_number"], unique=True)
    op.create_index("ix_orders_customer_phone", "orders", ["customer_phone"])
    op.create_index("ix_orders_customer_telegram_id", "orders", ["customer_telegram_id"])
    op.create_index("ix_orders_status", "orders", ["status"])
    op.create_index("ix_orders_courier_id", "orders", ["courier_id"])
    op.create_index("ix_orders_created_at", "orders", ["created_at"])

    op.create_table(
        "order_history",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("order_id", sa.Integer, sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", enum("order_status"), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("changed_by", sa.String(160), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_order_history_order_id", "order_history", ["order_id"])

    op.create_table(
        "courier_assignments",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("order_id", sa.Integer, sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("courier_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "assignment_status",
            enum("assignment_status"),
            nullable=False,
        ),
        sa.Column("reject_reason", sa.String(300), nullable=True),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_courier_assignments_order_id", "courier_assignments", ["order_id"])
    op.create_index("ix_courier_assignments_courier_id", "courier_assignments", ["courier_id"])
    op.create_index("ix_courier_assignments_assignment_status", "courier_assignments", ["assignment_status"])

    op.create_table(
        "customer_chats",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("phone", sa.String(32), nullable=False),
        sa.Column("telegram_id", sa.BigInteger, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("phone", name="uq_customer_chats_phone"),
    )
    op.create_index("ix_customer_chats_phone", "customer_chats", ["phone"])
    op.create_index("ix_customer_chats_telegram_id", "customer_chats", ["telegram_id"])


def downgrade() -> None:
    op.drop_table("customer_chats")
    op.drop_table("courier_assignments")
    op.drop_table("order_history")
    op.drop_table("orders")
    op.drop_table("users")
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for name in ENUMS:
            postgresql.ENUM(name=name).drop(bind, checkfirst=True)
