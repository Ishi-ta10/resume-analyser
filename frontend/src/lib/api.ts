// Thin fetch wrapper around the FastAPI backend.
// All calls go through `request`, which centralises error handling so hooks
// can surface clean, user-facing messages.

import type {
  CorpusStats,
  GapReport,
  InterviewReport,
  StartInterviewResponse,
  SubmitAnswerResponse,
  UploadResumeResponse,
} from './types'

const API_URL = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, '') ?? 'http://localhost:8000'

export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${API_URL}${path}`, {
      headers: options.body instanceof FormData ? undefined : { 'Content-Type': 'application/json' },
      ...options,
    })
  } catch {
    throw new ApiError('Could not reach the backend. Is it running on ' + API_URL + '?', 0)
  }

  if (!response.ok) {
    let detail = `Request failed (${response.status})`
    try {
      const body = await response.json()
      if (body?.detail) detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail)
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(detail, response.status)
  }

  return (await response.json()) as T
}

export const api = {
  uploadResume(file: File, userId?: string): Promise<UploadResumeResponse> {
    const form = new FormData()
    form.append('file', file)
    if (userId) form.append('user_id', userId)
    return request<UploadResumeResponse>('/upload-resume', { method: 'POST', body: form })
  },

  analyzeGaps(resumeId: string, targetRole: string): Promise<GapReport> {
    return request<GapReport>('/analyze-gaps', {
      method: 'POST',
      body: JSON.stringify({ resume_id: resumeId, target_role: targetRole }),
    })
  },

  getGapReport(reportId: string): Promise<GapReport> {
    return request<GapReport>(`/gap-report/${reportId}`)
  },

  corpusStats(): Promise<CorpusStats> {
    return request<CorpusStats>('/jd-corpus/stats')
  },

  startInterview(resumeId: string, gapReportId: string): Promise<StartInterviewResponse> {
    return request<StartInterviewResponse>('/start-interview', {
      method: 'POST',
      body: JSON.stringify({ resume_id: resumeId, gap_report_id: gapReportId }),
    })
  },

  submitAnswer(sessionId: string, answer: string): Promise<SubmitAnswerResponse> {
    return request<SubmitAnswerResponse>('/submit-answer', {
      method: 'POST',
      body: JSON.stringify({ session_id: sessionId, answer }),
    })
  },

  interviewReport(sessionId: string): Promise<InterviewReport> {
    return request<InterviewReport>(`/interview-report/${sessionId}`)
  },
}
