import enum


class Role(str, enum.Enum):
    admin = "admin"
    courier = "courier"


class OrderStatus(str, enum.Enum):
    new = "new"                # Buyurtma qabul qilindi
    preparing = "preparing"    # Tayyorlanmoqda
    assigned = "assigned"      # Kuryerga biriktirildi
    accepted = "accepted"      # Kuryer buyurtmani qabul qildi
    in_transit = "in_transit"  # Yo'lda
    delivered = "delivered"    # Yetkazib berildi
    cancelled = "cancelled"    # Bekor qilindi


class AssignmentStatus(str, enum.Enum):
    pending = "pending"
    accepted = "accepted"
    rejected = "rejected"
    completed = "completed"
    cancelled = "cancelled"


STATUS_LABELS = {
    OrderStatus.new: "Buyurtma qabul qilindi",
    OrderStatus.preparing: "Tayyorlanmoqda",
    OrderStatus.assigned: "Kuryerga biriktirildi",
    OrderStatus.accepted: "Kuryer buyurtmani qabul qildi",
    OrderStatus.in_transit: "Yo'lda",
    OrderStatus.delivered: "Yetkazib berildi",
    OrderStatus.cancelled: "Bekor qilindi",
}

FINAL_STATUSES = {OrderStatus.delivered, OrderStatus.cancelled}


def status_label(status) -> str:
    return STATUS_LABELS[OrderStatus(status)]
