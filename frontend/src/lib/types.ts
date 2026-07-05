// Shared API types — mirror the backend Pydantic models exactly.

export interface UploadResumeResponse {
  resume_id: string
  skills: string[]
  years_experience: number
  titles: string[]
  education: string[]
}

export interface WeightedSkill {
  skill: string
  weight: number
}

export interface SkillPoint {
  skill: string
  cluster_id: number
  x: number
  y: number
}

export interface ClusterSummary {
  cluster_id: number
  skills: string[]
}

export interface AnomalyReport {
  is_anomaly: boolean
  score: number
  reasons: string[]
  features: Record<string, number>
}

export interface GapReport {
  id?: string | null
  resume_id?: string | null
  target_role: string
  target_seniority?: string | null
  predicted_seniority?: string | null
  fit_score: number
  matched_skills: WeightedSkill[]
  missing_skills: WeightedSkill[]
  skill_points: SkillPoint[]
  skill_clusters: ClusterSummary[]
  anomaly: AnomalyReport
  retrieved_chunks: number
  avg_similarity: number
  trending_skills: WeightedSkill[]
}

export interface StartInterviewResponse {
  session_id: string
  question: string
  turn_number: number
}

export interface StarComponent {
  score: number
  feedback: string
}

export interface StarScores {
  situation: StarComponent
  task: StarComponent
  action: StarComponent
  result: StarComponent
  overall: number
  overall_feedback: string
}

export interface SubmitAnswerResponse {
  turn_number: number | null
  star_scores: StarScores | null
  ml_quality_label: string | null
  feedback: string | null
  done: boolean
  next_question: string | null
}

export interface TurnSummary {
  turn_number: number | null
  question: string | null
  answer: string | null
  star_scores: StarScores | null
  ml_quality_label: string | null
  feedback: string | null
}

export interface InterviewReport {
  session_id: string
  status: string
  target_role: string | null
  num_turns: number
  average_star: Record<string, number>
  turns: TurnSummary[]
}

export interface TrendingSkill {
  skill: string
  weight: number
}

export interface RoleCount {
  role_title: string
  seniority: string | null
  count: number
}

export interface CorpusStats {
  total_jds: number
  total_chunks: number
  topics: Record<number, string[]>
  trending_skills: TrendingSkill[]
  roles: RoleCount[]
}

// The three roles seeded in the JD corpus.
export const SEEDED_ROLES = [
  'Data Scientist',
  'Machine Learning Engineer',
  'AI Engineer',
] as const
