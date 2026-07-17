import { MessageSquarePlus, Clock3 } from 'lucide-react'

import type { Conversation } from '@/types/chat'

interface ChatSidebarProps {
  conversations: Conversation[]
  activeConversationId: string | null
  onNewChat: () => void
  onSelectConversation: (conversationId: string) => void
  onClose?: () => void
}

export function ChatSidebar({ conversations, activeConversationId, onNewChat, onSelectConversation, onClose }: ChatSidebarProps) {
  return (
    <aside className="flex h-full flex-col border-r border-slate-200/80 bg-white/90 backdrop-blur-xl dark:border-slate-800 dark:bg-slate-950/80">
      <div className="flex items-center justify-between gap-3 border-b border-slate-200/70 px-4 py-4 dark:border-slate-800">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-sky-500 dark:text-sky-300">History</p>
          <h2 className="mt-1 text-lg font-semibold text-slate-950 dark:text-slate-50">Conversations</h2>
        </div>
        {onClose && (
          <button
            type="button"
            onClick={onClose}
            className="rounded-full border border-slate-200 px-3 py-1 text-xs text-slate-600 dark:border-slate-700 dark:text-slate-300 lg:hidden"
          >
            Close
          </button>
        )}
      </div>

      <div className="p-4">
        <button
          type="button"
          onClick={onNewChat}
          className="inline-flex w-full items-center justify-center gap-2 rounded-2xl bg-slate-950 px-4 py-3 text-sm font-semibold text-white transition hover:-translate-y-0.5 hover:bg-slate-800 dark:bg-white dark:text-slate-950 dark:hover:bg-slate-100"
        >
          <MessageSquarePlus size={16} />
          New chat
        </button>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto px-2 pb-4">
        {conversations.length === 0 ? (
          <div className="mx-2 rounded-2xl border border-dashed border-slate-300 p-4 text-sm text-slate-500 dark:border-slate-700 dark:text-slate-400">
            No conversations yet. Start a new chat to build history.
          </div>
        ) : (
          <ul className="space-y-2 px-2">
            {conversations.map((conversation) => {
              const active = conversation.id === activeConversationId
              return (
                <li key={conversation.id}>
                  <button
                    type="button"
                    onClick={() => onSelectConversation(conversation.id)}
                    className={`w-full rounded-2xl border px-4 py-3 text-left transition ${
                      active
                        ? 'border-sky-500/40 bg-sky-500/10 text-slate-950 dark:text-slate-50'
                        : 'border-transparent bg-slate-50 text-slate-700 hover:border-slate-200 hover:bg-slate-100 dark:bg-slate-900 dark:text-slate-300 dark:hover:border-slate-700 dark:hover:bg-slate-900/80'
                    }`}
                  >
                    <div className="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
                      <Clock3 size={13} />
                      {new Date(conversation.updatedAt).toLocaleString()}
                    </div>
                    <div className="mt-2 overflow-hidden whitespace-nowrap text-ellipsis text-sm font-medium">
                      {conversation.title}
                    </div>
                    <div className="mt-2 text-xs text-slate-500 dark:text-slate-400">
                      {conversation.messages.length} messages
                    </div>
                  </button>
                </li>
              )
            })}
          </ul>
        )}
      </div>
    </aside>
  )
}
