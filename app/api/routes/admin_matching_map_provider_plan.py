def _map_provider_plan() -> dict[str, object]:
    docs = [
        {
            "label": "高德 Web 服务概述",
            "url": "https://lbs.amap.com/api/webservice/summary",
        },
        {
            "label": "地理编码 API",
            "url": "https://lbs.amap.com/api/webservice/guide/api/georegeo",
        },
        {
            "label": "路径规划 API",
            "url": "https://lbs.amap.com/api/webservice/guide/api/direction",
        },
        {
            "label": "基础服务计费说明",
            "url": "https://lbs.amap.com/pages/base_service_price",
        },
    ]
    return {
        "selected_provider": "高德 Web 服务",
        "selected_provider_reason": (
            "高德 Web 服务同时覆盖地理编码和驾车路径规划，国内地址识别更贴近当前物流场景；"
            "基础 LBS 服务有官方月配额，配合本地缓存后成本更可控。"
        ),
        "free_quota_summary": (
            "基础 LBS 月配额：个人认证 15 万次，企业认证 300 万次，"
            "企业技术服务许可 900 万次。"
        ),
        "free_quota_note": (
            "高德基础 LBS 服务官方配额页显示：个人认证开发者月配额 15 万次、企业认证开发者"
            "300 万次、企业认证开发者（技术服务许可）900 万次；超额后按官方计费规则"
            "消耗流量包或付费。"
        ),
        "docs": docs,
    }
