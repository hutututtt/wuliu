import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.db.session import Base
from app.models import Customer, Message, WeComAuditState
from app.services.message_ingest import MessageIngestService
from app.services.wecom_audit_client import WeComAuditClient
from app.services.wecom_audit_sync import WeComAuditSyncService
from app.services.wecom_group_sync import WeComGroupSyncService


class WeComAuditIngestTest(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
        Base.metadata.create_all(bind=self.engine)
        self.SessionLocal = sessionmaker(bind=self.engine)

    def test_audit_group_customer_message_is_ingested_and_parsed(self) -> None:
        with self.SessionLocal() as db:
            message = MessageIngestService(db).ingest_audit_message(
                {
                    "seq": 10,
                    "msgid": "audit-msg-1",
                    "action": "send",
                    "from": "wm_customer_1",
                    "tolist": ["staff_1"],
                    "roomid": "wr_group_1",
                    "msgtype": "text",
                    "text": {"content": "明天广州到上海，13米高栏，12吨"},
                }
            )

            self.assertIsNotNone(message)
            self.assertEqual(message.source, "wecom_audit_group")
            self.assertEqual(message.sender_type, "customer")
            self.assertEqual(message.roomid, "wr_group_1")
            self.assertEqual(message.audit_seq, 10)
            self.assertIsNotNone(message.classification)

            customer = db.scalar(
                select(Customer).where(Customer.wecom_external_userid == "wm_customer_1")
            )
            self.assertIsNotNone(customer)
            self.assertEqual(customer.source_channel, "wecom_audit_group")

    def test_audit_staff_message_is_stored_without_business_parse(self) -> None:
        with self.SessionLocal() as db:
            message = MessageIngestService(db).ingest_audit_message(
                {
                    "seq": 11,
                    "msgid": "audit-msg-2",
                    "action": "send",
                    "from": "staff_1",
                    "tolist": ["wm_customer_1"],
                    "msgtype": "text",
                    "text": {"content": "收到，我来处理"},
                }
            )

            self.assertIsNotNone(message)
            self.assertEqual(message.source, "wecom_audit_dm")
            self.assertEqual(message.sender_type, "staff")
            self.assertIsNotNone(message.customer_id)
            self.assertIsNone(message.classification)
            customer = db.get(Customer, message.customer_id)
            self.assertEqual(customer.wecom_external_userid, "wm_customer_1")
            self.assertEqual(customer.source_channel, "wecom_audit_dm")

    def test_audit_group_staff_message_binds_unique_room_customer_without_parse(self) -> None:
        with self.SessionLocal() as db:
            ingest = MessageIngestService(db)
            customer_message = ingest.ingest_audit_message(
                {
                    "seq": 12,
                    "msgid": "audit-msg-3",
                    "action": "send",
                    "from": "wm_customer_2",
                    "tolist": ["staff_1"],
                    "roomid": "wr_group_2",
                    "msgtype": "text",
                    "text": {"content": "明天广州到上海，13米高栏，12吨"},
                }
            )
            staff_message = ingest.ingest_audit_message(
                {
                    "seq": 13,
                    "msgid": "audit-msg-4",
                    "action": "send",
                    "from": "staff_1",
                    "tolist": ["wm_customer_2"],
                    "roomid": "wr_group_2",
                    "msgtype": "text",
                    "text": {"content": "收到，我来跟进资料"},
                }
            )

            self.assertIsNotNone(customer_message)
            self.assertIsNotNone(staff_message)
            self.assertEqual(staff_message.sender_type, "staff")
            self.assertEqual(staff_message.customer_id, customer_message.customer_id)
            self.assertIsNone(staff_message.classification)

    def test_audit_sync_can_read_sample_file_and_advance_seq(self) -> None:
        sample = Path(tempfile.mkdtemp()) / "sample.json"
        sample.write_text(
            """
            {
              "chatdata": [
                {
                  "seq": 5,
                  "plain": {
                    "seq": 5,
                    "msgid": "audit-msg-5",
                    "action": "send",
                    "from": "wm_customer_5",
                    "tolist": ["staff_1"],
                    "roomid": "wr_group_5",
                    "msgtype": "text",
                    "text": {"content": "广州到深圳，4米2，今天装"}
                  }
                }
              ]
            }
            """,
            encoding="utf-8",
        )
        with patch("app.services.wecom_audit_client.settings.wecom_audit_sample_path", str(sample)):
            with self.SessionLocal() as db:
                result = WeComAuditSyncService(db).sync(limit=100, max_pages=1)
                state = db.scalar(select(WeComAuditState))
                message = db.scalar(select(Message).where(Message.external_msg_id == "audit-msg-5"))

            self.assertEqual(result["messages"], 1)
            self.assertEqual(result["last_seq"], 5)
            self.assertEqual(state.last_seq, 5)
            self.assertIsNotNone(message)

    def test_group_sync_reports_missing_contact_secret(self) -> None:
        with patch("app.services.wecom_group_sync.settings.wecom_contact_secret", ""):
            with self.SessionLocal() as db:
                result = WeComGroupSyncService(db).sync()

        self.assertEqual(result["status"], "missing_config")
        self.assertIn("WECOM_CONTACT_SECRET", result["message"])

    def test_real_audit_mode_requires_sdk_path(self) -> None:
        with (
            patch("app.services.wecom_audit_client.settings.wecom_audit_sample_path", ""),
            patch("app.services.wecom_audit_client.settings.wecom_audit_enabled", True),
            patch("app.services.wecom_audit_client.settings.wecom_audit_sdk_path", ""),
        ):
            with self.assertRaises(NotImplementedError) as context:
                WeComAuditClient().get_chat_data(0)

        self.assertIn("WECOM_AUDIT_SDK_PATH", str(context.exception))


if __name__ == "__main__":
    unittest.main()
