// Model-independent AI contract (implemented server-side in services/ai/caelum_ai).
// The frontend never talks to a model provider directly; this file documents
// the interface every provider implements.

export interface ChatMessageWire {
  role: 'system' | 'user' | 'assistant' | 'tool';
  content: string;
  toolCallId?: string;
}

export interface AstrologyChatRequest {
  messages: ChatMessageWire[];
  tools: { name: string; description: string; parameters: Record<string, unknown> }[];
  settings: {
    model: string; temperature: number; maxOutputTokens: number; contextWindow: number;
    timeoutSeconds: number; stream: boolean; toolCalling: boolean;
  };
  language: string;
  context: Record<string, unknown>;
}

export type AstrologyChatChunk =
  | { type: 'text'; text: string }
  | { type: 'tool_call'; toolCall: { id: string; name: string; arguments: Record<string, unknown> } }
  | { type: 'usage'; usage: { input_tokens: number; output_tokens: number } }
  | { type: 'done'; finishReason: string }
  | { type: 'error'; error: string };

export interface ModelCapabilities {
  provider: string; model: string; streaming: boolean; toolCalling: boolean;
  maxContextTokens: number; languages: string[]; isMock: boolean;
}

export interface AstrologyAIProvider {
  generateResponse(request: AstrologyChatRequest): AsyncIterable<AstrologyChatChunk>;
  getCapabilities(): ModelCapabilities;
}
