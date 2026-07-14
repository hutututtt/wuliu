import type {FollowUp} from "@/api/dispatch";

export type AutoReplyState = {
  kind: "none" | "failed" | "draft" | "match_draft" | "sent" | "skipped" | "other";
  label: string;
  hint: string;
  tone: "danger" | "warning" | "success" | "primary" | "default";
  action: string;
};

export function autoReplyState(row: Pick<FollowUp, "follow_type" | "title" | "content">): AutoReplyState {
  if (row.follow_type !== "auto_reply") {
    return {kind: "none", label: "自动追问", hint: "", tone: "default", action: ""};
  }
  const title = row.title || "";
  const content = row.content || "";
  if (
    title.includes("已发送")
    || content.includes("已自动发送：")
    || content.includes("已人工发送：")
    || content.includes("已从跟进页发送自动追问")
  ) {
    return {
      kind: "sent",
      label: "追问已发送",
      hint: "自动追问已经发出，等待客户补充或后续回复",
      tone: "success",
      action: "查看消息记录",
    };
  }
  if (title.includes("已跳过") || content.includes("自动追问已跳过") || content.includes("本次跳过")) {
    return {
      kind: "skipped",
      label: "追问已跳过",
      hint: "客服已人工处理或 24 小时内重复，通常无需再发",
      tone: "default",
      action: "查看上下文",
    };
  }
  if (title.includes("匹配补资料草稿") || content.includes(":missing_reply_draft") || content.includes("来源：匹配")) {
    return {
      kind: "match_draft",
      label: "匹配补资料草稿",
      hint: "匹配通知被资料阻塞，先把建议话术发给对应客户",
      tone: "warning",
      action: "去匹配调度补资料",
    };
  }
  if (title.includes("待人工处理") || content.includes("自动追问未发送") || content.includes("建议人工发送：")) {
    return {
      kind: "failed",
      label: "追问失败",
      hint: "企微自动追问没有发出，需要人工复制话术发送",
      tone: "danger",
      action: "去消息页人工发送",
    };
  }
  if (title.includes("草稿") || content.includes("建议发送：")) {
    return {
      kind: "draft",
      label: "追问草稿",
      hint: "客服复核后把建议话术发给客户，补齐缺失字段",
      tone: "warning",
      action: "去会话中心补资料",
    };
  }
  return {
    kind: "other",
    label: "自动追问",
    hint: "查看追问上下文，判断是否需要人工补发",
    tone: "warning",
    action: "查看上下文",
  };
}

export function autoReplySuggestedText(row: Pick<FollowUp, "follow_type" | "status" | "title" | "content">) {
  if (row.follow_type !== "auto_reply") return "";
  if (row.status !== "open") return "";
  const state = autoReplyState(row);
  if (!["draft", "match_draft", "failed"].includes(state.kind)) return "";
  const content = row.content || "";
  const lines = content.split(/\r?\n/);
  const collected: string[] = [];
  let collecting = false;
  for (const rawLine of lines) {
    const text = rawLine.trim();
    const prefix = ["建议人工发送：", "建议发送：", "建议人工发送:", "建议发送:"].find((item) =>
      text.startsWith(item)
    );
    if (prefix) {
      collecting = true;
      collected.push(text.slice(prefix.length).trim());
      continue;
    }
    if (!collecting) continue;
    if (
      text.startsWith("缺失字段：")
      || text.startsWith("缺失字段:")
      || text.startsWith("来源：")
      || text.startsWith("来源:")
      || text.startsWith("business_session:")
      || text.startsWith("auto_reply:")
      || text.startsWith("match:")
      || text.startsWith("customer:")
    ) {
      break;
    }
    collected.push(rawLine.trimEnd());
  }
  return collected.join("\n").trim();
}
