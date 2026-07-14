def _wecom_missing_external_userid_detail() -> dict[str, str]:
    return {
        "code": "missing_external_userid",
        "message": "客户缺企微客户ID",
        "advice": "先补齐客户企微身份，或改用电话/私微人工发送。",
    }


def _wecom_missing_open_kfid_detail() -> dict[str, str]:
    return {
        "code": "missing_open_kfid",
        "message": "客户缺客服账号",
        "advice": "先补齐客服账号 open_kfid，或改用电话/私微人工发送。",
    }


def _wecom_request_failed_detail() -> dict[str, str]:
    return {"code": "wecom_request_failed", "message": "企微请求失败"}
