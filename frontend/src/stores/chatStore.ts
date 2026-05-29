import { create } from "zustand";

interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  thoughtProcess?: string[];
  sources?: Array<{
    document: string;
    chunk: string;
    score: number | null;
  }>;
}

interface ChatState {
  messages: ChatMessage[];
  loading: boolean;
  addMessage: (msg: ChatMessage) => void;
  setLoading: (v: boolean) => void;
  clearMessages: () => void;
}

export const useChatStore = create<ChatState>((set) => ({
  messages: [],
  loading: false,
  addMessage: (msg) =>
    set((s) => ({ messages: [...s.messages, msg] })),
  setLoading: (v) => set({ loading: v }),
  clearMessages: () => set({ messages: [] }),
}));
