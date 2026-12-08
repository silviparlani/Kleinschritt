export type Phase = 'reading' | 'teaching' | 'answering' | 'feedback' | 'complete'
export type Feedback = { title: string; message: string; example: string; assisted: boolean; reviewNote: string; tone: string }
export type Block = {
  id: string; sessionId: string; version: number; status: string; phase: Phase;
  cursor: number; total: number; completed: number; draft: string; title: string;
  kind?: 'skill-practice' | 'generated-reading' | 'mastery-test';
  topicId?: string;
  skill: 'reading' | 'listening' | 'writing' | 'speaking' | 'vocabulary';
  estimatedMinutes: number; reason: string; hasMore: boolean; opportunityId?: string;
  practiceTopic?: string; practiceLevel?: string;
  reading?: { title: string; passage: string; source: 'generated'; level: string };
  task?: { prompt: string; stimulus?: string; responseKeys: string[]; audioText?: string;
    audioRequired?: boolean; audioStage?: number; tutorPrompt?: string; exchanges?: number; turn?: number };
  teaching?: { title: string; explanation: string; example: string } | null;
  assisted?: boolean; feedback?: Feedback | null;
}
export type Home = { resume: Block | null; saved: Block[]; practiced: number; introduced: number; due: number; recommendation: { title: string; description: string } }
export type Topic = { id: string; label: string; kind: string; state: string; checked: boolean }
export type Unit = { id: string; title: string; goal: string; level: string; available: boolean; topics: Topic[] }
export type Progress = { targets: { id: string; label: string; facet: string; skill: string; state: string; dueAt: string | null }[]; skills: { skill: string; attempts: number; state: string }[] }
export type Concepts = { vocabulary: { id: string; form: string; meaning: string; gender: string; plural: string }[]; grammar: { id: string; title: string; description: string }[] }
export type TutorMessage = { role: 'user' | 'assistant'; text: string }
export type Introduction = {
  topicId: string; title: string; level: string; unitTitle: string; completed: boolean;
  practiceSkills: string[];
  progress: { skill: string; label: string; state: string; percent: number }[];
  lesson: { id: string; introduction: string; usage: string[];
    examples: { german: string; english: string; note: string }[]; notes: string[] } | null;
  messages: TutorMessage[];
}
