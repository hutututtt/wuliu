def friendly_wecom_error(error_text: str) -> tuple[int, dict[str, str]]:
    if "95018" in error_text:
        return 409, {
            "code": "95018",
            "message": "当前客服会话状态不允许通过 API 回复。",
            "advice": (
                "请让客户再发送一条消息后重试；如果会话已被人工接待或已结束，"
                "需要先在企业微信客服后台调整会话状态。"
            ),
        }
    if "95001" in error_text:
        return 429, {
            "code": "95001",
            "message": "企业微信客服消息发送次数已达限制。",
            "advice": "请等待客户再次发送消息后再回复。",
        }
    if "95002" in error_text:
        return 409, {
            "code": "95002",
            "message": "已超过企业微信允许的客服消息发送时间窗口。",
            "advice": "请让客户重新发送一条消息后再回复。",
        }
    return 502, {
        "code": "wecom_send_failed",
        "message": "企业微信客服消息发送失败。",
        "advice": error_text,
    }
