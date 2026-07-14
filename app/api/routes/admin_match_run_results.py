def _match_run_summary(result: dict[str, int]) -> str:
    return (
        f"重新匹配：新增 {result['created']} 条，更新 {result['updated']} 条，"
        f"跳过 {result.get('skipped', 0)} 条"
    )
