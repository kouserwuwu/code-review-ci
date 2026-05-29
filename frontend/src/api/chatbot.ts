import api from "./client";

export interface ChatResponse {
  answer: string;
  thought_process: string[];
  sources: Array<{
    document: string;
    chunk: string;
    score: number | null;
  }>;
  tokens_used: Record<string, unknown>;
}

export interface Conversation {
  id: string;
  status: string;
  created_at: number;
  updated_at: number;
}

export interface KnowledgeDoc {
  name: string;
  size: number;
}

// ── Chat ──
export function sendMessage(message: string): Promise<ChatResponse> {
  return api.post("/chatbot/chat", { message }).then((r) => r.data);
}

export function clearMemory(): Promise<unknown> {
  return api.post("/chatbot/clear").then((r) => r.data);
}

// ── Conversations ──
export function listConversations(): Promise<{
  conversations: Conversation[];
  count: number;
}> {
  return api.get("/chatbot/conversations").then((r) => r.data);
}

export function getMessages(convId: string): Promise<{
  conversation_id: string;
  messages: Array<{ role: string; content: string; time: number }>;
}> {
  return api.get(`/chatbot/conversations/${convId}/messages`).then((r) => r.data);
}

export function closeConversation(convId: string): Promise<unknown> {
  return api.post(`/chatbot/conversations/${convId}/close`).then((r) => r.data);
}

// ── Knowledge ──
export function listKnowledge(): Promise<{ documents: KnowledgeDoc[] }> {
  return api.get("/chatbot/knowledge").then((r) => r.data);
}

export function reloadKnowledge(): Promise<unknown> {
  return api.post("/chatbot/knowledge/reload").then((r) => r.data);
}

export function addKnowledge(name: string, content: string): Promise<unknown> {
  return api
    .post("/chatbot/knowledge", null, { params: { name, content } })
    .then((r) => r.data);
}

export function deleteKnowledge(name: string): Promise<unknown> {
  return api.delete(`/chatbot/knowledge/${name}`).then((r) => r.data);
}
