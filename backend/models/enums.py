import enum


class StockStatus(str, enum.Enum):
    in_stock = "in_stock"
    low = "low"
    out_of_stock = "out_of_stock"


class StockSource(str, enum.Enum):
    owner_dashboard = "owner_dashboard"
    ping_reply = "ping_reply"
    csv_upload = "csv_upload"
    crowd = "crowd"


class HoldStatus(str, enum.Enum):
    pending = "pending"
    accepted = "accepted"
    declined = "declined"
    expired = "expired"
    cancelled = "cancelled"


class PingStatus(str, enum.Enum):
    pending = "pending"
    answered = "answered"
    expired = "expired"


class PharmacyStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
