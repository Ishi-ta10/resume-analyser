import type { ReactNode } from 'react'

/**
 * A calm, low-chrome conversation block. The interviewer's questions sit left
 * with a signal accent rule; the candidate's answers sit right. Deliberately
 * quieter than a chat-app bubble stream.
 */
export function ChatBubble({ role, children }: { role: 'question' | 'answer'; children: ReactNode }) {
  const isQuestion = role === 'question'
  return (
    <div className={`flex ${isQuestion ? 'justify-start' : 'justify-end'}`}>
      <div
        className={
          isQuestion
            ? 'max-w-[88%] rounded-lg border border-line border-l-2 border-l-signal/70 bg-surface px-4 py-3 sm:max-w-[82%]'
            : 'max-w-[88%] rounded-lg border border-line bg-surface2 px-4 py-3 sm:max-w-[82%]'
        }
      >
        <div
          className={`mb-1.5 font-mono text-[10px] uppercase tracking-[0.16em] ${
            isQuestion ? 'text-signal' : 'text-matched'
          }`}
        >
          {isQuestion ? 'Interviewer' : 'You'}
        </div>
        <div className="whitespace-pre-wrap text-sm leading-relaxed text-ink">{children}</div>
      </div>
    </div>
  )
}
