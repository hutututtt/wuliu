import {defineStore} from "pinia";

import {
  debugMessageParser,
  fetchDictionaries,
  type DictionaryMap,
  type ParserDebugResult,
  updateDictionary,
} from "@/api/dictionaries";

export const useDictionariesStore = defineStore("dictionaries", {
  state: () => ({
    dictionaries: {} as DictionaryMap,
    loading: false,
    saving: {} as Record<string, boolean>,
    parserLoading: false,
    parserResult: null as ParserDebugResult | null,
  }),
  getters: {
    entries: (state) => Object.values(state.dictionaries),
  },
  actions: {
    async load() {
      this.loading = true;
      try {
        this.dictionaries = await fetchDictionaries();
      } finally {
        this.loading = false;
      }
    },
    async save(name: string, words: string[]) {
      this.saving[name] = true;
      try {
        const dictionary = await updateDictionary(name, words);
        this.dictionaries[name] = dictionary;
        return dictionary;
      } finally {
        this.saving[name] = false;
      }
    },
    async debugParser(text: string, customerId: number | null) {
      this.parserLoading = true;
      try {
        this.parserResult = await debugMessageParser({text, customer_id: customerId});
        return this.parserResult;
      } finally {
        this.parserLoading = false;
      }
    },
  },
});
