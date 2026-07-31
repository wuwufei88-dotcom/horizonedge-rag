export interface ChunkInfo {
  rank: number;
  text: string;
  source: string;
  dense_score: number;
  sparse_score: number;
  rrf_score: number;
}

export interface Citation {
  source: string;
  text: string;
  score: number;
}

export interface QueryResult {
  question: string;
  answer: string;
  sources: string[];
  contexts: Citation[];
  timings_ms: {
    retrieval: number;
    rerank: number;
    generation: number;
    total: number;
  };
  tokens: number;
}

export interface DocumentInfo {
  name: string;
  size: number;
  uploaded_at: string;
  status: 'indexed' | 'pending' | 'error';
}

export interface SystemStatus {
  milvus_connected: boolean;
  llm_available: boolean;
  collection_count: number;
  uptime_seconds: number;
}

export interface DebugChunk {
  rank: number;
  text: string;
  source: string;
  dense_score: number;
  sparse_score: number;
  rrf_score: number;
}

export type StreamEvent =
  | { type: 'token'; content: string }
  | { type: 'metadata' } & QueryResult
  | { type: 'error'; content: string }
  | { type: 'done' };
