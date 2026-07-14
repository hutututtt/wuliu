import {defineStore} from "pinia";

import {
  commitSession,
  commitSessions,
  fetchAttachmentMessages,
  fetchMessages,
  fetchMessageTrainingStatus,
  fetchSessionReplyDraft,
  fetchSessions,
  reprocessMessage,
  reprocessMessages,
  sendCustomerReply,
  transcribeAttachment,
  type BusinessSession,
  type Message,
  type MessageList,
  type MessageTrainingStatus,
  updateMessageTrainingLabel,
  updateProcessedContent,
} from "@/api/workflow";

export const useWorkflowStore = defineStore("workflow", {
  state: () => ({
    messages: {
      items: [],
      total: 0,
      limit: 100,
      offset: 0,
      has_more: false,
    } as MessageList,
    attachments: {
      items: [],
      total: 0,
      limit: 50,
      offset: 0,
      has_more: false,
    } as MessageList,
    trainingStatus: null as MessageTrainingStatus | null,
    sessions: [] as BusinessSession[],
    loadingMessages: false,
    loadingAttachments: false,
    loadingTrainingStatus: false,
    loadingSessions: false,
    working: false,
  }),
  actions: {
    async loadMessages(params: URLSearchParams) {
      this.loadingMessages = true;
      try {
        this.messages = await fetchMessages(params);
      } finally {
        this.loadingMessages = false;
      }
    },
    async loadAttachments(params: URLSearchParams) {
      this.loadingAttachments = true;
      try {
        this.attachments = await fetchAttachmentMessages(params);
      } finally {
        this.loadingAttachments = false;
      }
    },
    async sendReply(customerId: number, content: string) {
      this.working = true;
      try {
        return await sendCustomerReply(customerId, content);
      } finally {
        this.working = false;
      }
    },
    async saveProcessedContent(message: Message, processedContent: string) {
      this.working = true;
      try {
        return await updateProcessedContent(message.id, processedContent);
      } finally {
        this.working = false;
      }
    },
    async transcribeAttachment(message: Message) {
      this.working = true;
      try {
        return await transcribeAttachment(message.id);
      } finally {
        this.working = false;
      }
    },
    async loadTrainingStatus() {
      this.loadingTrainingStatus = true;
      try {
        this.trainingStatus = await fetchMessageTrainingStatus();
      } finally {
        this.loadingTrainingStatus = false;
      }
    },
    async labelMessage(message: Message, label: "business" | "other" | null) {
      this.working = true;
      try {
        return await updateMessageTrainingLabel(message.id, label);
      } finally {
        this.working = false;
      }
    },
    async reprocessOne(message: Message) {
      this.working = true;
      try {
        return await reprocessMessage(message.id);
      } finally {
        this.working = false;
      }
    },
    async reprocessFiltered(params: URLSearchParams) {
      this.working = true;
      try {
        return await reprocessMessages(params);
      } finally {
        this.working = false;
      }
    },
    async loadSessions(params: URLSearchParams) {
      this.loadingSessions = true;
      try {
        this.sessions = await fetchSessions(params);
      } finally {
        this.loadingSessions = false;
      }
    },
    async getSessionDraft(sessionId: number) {
      this.working = true;
      try {
        return await fetchSessionReplyDraft(sessionId);
      } finally {
        this.working = false;
      }
    },
    async commitOne(sessionId: number) {
      this.working = true;
      try {
        return await commitSession(sessionId);
      } finally {
        this.working = false;
      }
    },
    async commitReady(sessionIds: number[]) {
      this.working = true;
      try {
        return await commitSessions(sessionIds);
      } finally {
        this.working = false;
      }
    },
  },
});
