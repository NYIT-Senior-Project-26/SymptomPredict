const API_URL = process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000/api/v1';

export type Urgency = 'self_care' | 'see_doctor' | 'urgent_care' | 'emergency';

export interface SymptomInput {
  symptoms: string[];
  age?: number;
  sex?: 'male' | 'female' | 'other';
  duration_days?: number;
  notes?: string;
}

export interface Condition {
  name: string;
  likelihood: 'low' | 'medium' | 'high';
  rationale: string;
}

export interface PredictionResult {
  conditions: Condition[];
  urgency: Urgency;
  recommended_specialty: string;
  advice: string;
  disclaimer: string;
}

// Intake chatbots (POST /chat/symptoms, /chat/medications). The server keeps no
// chat state: send the whole conversation every turn. A local greeting bubble at
// the start is fine; the last message must be from the user.

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
}

/** ML-ready symptom: `name` is a model feature (e.g. "skin_rash"), severity 1-10. */
export interface Symptom {
  name: string;
  severity: number;
}

export interface RedFlagMatch {
  rule_id: string;
  name: string;
  matched_symptoms: string[];
  explanation: string;
}

export interface SymptomChatResponse {
  reply: string;
  symptoms: Symptom[];
  pending_severity: string[];
  unmatched: string[];
  red_flags: RedFlagMatch[];
  /** Show the emergency screen now; don't wait for intake to finish. */
  emergency: boolean;
  /** `symptoms` is a complete, valid triage payload. */
  ready_for_prediction: boolean;
}

/** Mirrors backend shared/patient.py Medication. */
export interface Medication {
  name: string;
  frequency: string;
  dosage: number | null;
  unit: string | null;
  route: string;
  prescribed: boolean;
}

export interface MedicationChatResponse {
  reply: string;
  medications: Medication[];
  incomplete: { name: string; missing: string[] }[];
  ready_for_prediction: boolean;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`API ${res.status}: ${body}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  predict: (input: SymptomInput) =>
    request<PredictionResult>('/predict', { method: 'POST', body: JSON.stringify(input) }),

  nearbyProviders: (specialty: string, lat: number, lng: number) =>
    request<unknown[]>(
      `/providers/nearby?specialty=${encodeURIComponent(specialty)}&lat=${lat}&lng=${lng}`,
    ),

  symptomChat: (messages: ChatMessage[]) =>
    request<SymptomChatResponse>('/chat/symptoms', { method: 'POST', body: JSON.stringify({ messages }) }),

  medicationChat: (messages: ChatMessage[]) =>
    request<MedicationChatResponse>('/chat/medications', { method: 'POST', body: JSON.stringify({ messages }) }),

  searchMedication: (name: string) =>
    request<unknown[]>(`/medications/search?name=${encodeURIComponent(name)}`),
};
