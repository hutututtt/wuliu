import {defineStore} from "pinia";

import {
  draftMatchNotices,
  fetchFollowUps,
  fetchMatches,
  fetchMatchNotices,
  markMatchNoticesManualSent,
  sendMatchNotices,
  sendFollowUpAutoReply,
  type FollowUp,
  type MatchNotice,
  type MatchRecord,
  runMatches,
  updateFollowUp,
} from "@/api/dispatch";

export const useDispatchStore = defineStore("dispatch", {
  state: () => ({
    matches: [] as MatchRecord[],
    notices: [] as MatchNotice[],
    followUps: [] as FollowUp[],
    loadingMatches: false,
    loadingNotices: false,
    loadingFollowUps: false,
    working: false,
  }),
  actions: {
    async loadMatches(params: URLSearchParams) {
      this.loadingMatches = true;
      try {
        this.matches = await fetchMatches(params);
      } finally {
        this.loadingMatches = false;
      }
    },
    async runMatches() {
      this.working = true;
      try {
        return await runMatches();
      } finally {
        this.working = false;
      }
    },
    async draftNotices(items: Array<{match_id: number; target: "cargo" | "driver"}>) {
      this.working = true;
      try {
        return await draftMatchNotices(items);
      } finally {
        this.working = false;
      }
    },
    async sendNotices(items: Array<{match_id: number; target: "cargo" | "driver"}>) {
      this.working = true;
      try {
        return await sendMatchNotices(items);
      } finally {
        this.working = false;
      }
    },
    async markNoticesManualSent(items: Array<{match_id: number; target: "cargo" | "driver"}>, note?: string) {
      this.working = true;
      try {
        return await markMatchNoticesManualSent(items, note);
      } finally {
        this.working = false;
      }
    },
    async loadNotices(params: URLSearchParams) {
      this.loadingNotices = true;
      try {
        this.notices = await fetchMatchNotices(params);
      } finally {
        this.loadingNotices = false;
      }
    },
    async loadFollowUps(params: URLSearchParams) {
      this.loadingFollowUps = true;
      try {
        this.followUps = await fetchFollowUps(params);
      } finally {
        this.loadingFollowUps = false;
      }
    },
    async patchFollowUp(id: number, status: string) {
      this.working = true;
      try {
        return await updateFollowUp(id, {status});
      } finally {
        this.working = false;
      }
    },
    async sendAutoReplyFollowUp(id: number) {
      this.working = true;
      try {
        return await sendFollowUpAutoReply(id);
      } finally {
        this.working = false;
      }
    },
  },
});
