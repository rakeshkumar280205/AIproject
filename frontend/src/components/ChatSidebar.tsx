import { MessageSquarePlus, Clock3, Pin, Search } from 'lucide-react'
import { useState } from 'react'

import type { Conversation } from '@/types/chat'

interface ChatSidebarProps {
  conversations: Conversation[]
  activeConversationId: string | null
  onNewChat: () => void
  onSelectConversation: (conversationId: string) => void
  onTogglePin?: (conversationId: string) => void
  onClose?: () => void
}

export function ChatSidebar({
  conversations,
  activeConversationId,
  onNewChat,
  onSelectConversation,
  onTogglePin,
  onClose,
}: ChatSidebarProps) {
  const [searchQuery, setSearchQuery] = useState('')

  const filtered = conversations.filter((c) =>
    c.title.toLowerCase().includes(searchQuery.toLowerCase())
  )

  const pinned = filtered.filter((c) => c.pinned)
  const unpinned = filtered.filter((c) => !c.pinned)

  function renderConversationCard(conversation: Conversation) {
    const active = conversation.id === activeConversationId
    return (
      <li key={conversation.id} className="relative group">
        <button
          type="button"
          onClick={() => onSelectConversation(conversation.id)}
          className={`w-full rounded-2xl border px-4 py-3 text-left transition ${
            active
              ? 'border-sky-500/40 bg-sky-500/10 text-slate-950 dark:text-slate-50'
              : 'border-transparent bg-slate-50 text-slate-700 hover:border-slate-200 hover:bg-slate-100 dark:bg-slate-900 dark:text-slate-300 dark:hover:border-slate-700 dark:hover:bg-slate-900/80'
          }`}
        >
          <div className="flex items-center justify-between gap-2 text-xs text-slate-500 dark:text-slate-400">
            <div className="flex items-center gap-1">
              <Clock3 size={13} />
              {new Date(conversation.updatedAt).toLocaleString()}
            </div>
            {onTogglePin && (
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation()
                  onTogglePin(conversation.id)
                }}
                className="opacity-0 group-hover:opacity-100 focus:opacity-100 transition rounded p-1 hover:bg-slate-200 dark:hover:bg-slate-800 text-slate-400 hover:text-sky-500"
                title={conversation.pinned ? 'Unpin conversation' : 'Pin conversation'}
              >
                <Pin size={12} className={conversation.pinned ? 'fill-sky-500 text-sky-500' : ''} />
              </button>
            )}
          </div>
          <div className="mt-2 overflow-hidden whitespace-nowrap text-ellipsis text-sm font-medium pr-6">
            {conversation.title}
          </div>
          <div className="mt-2 flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
            <span>{conversation.messages.length} messages</span>
            {conversation.pinned && (
              <span className="flex items-center gap-0.5 text-sky-500 dark:text-sky-400">
                <Pin size={10} className="fill-current" /> Pinned
              </span>
            )}
          </div>
        </button>
      </li>
    )
  }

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

      <div className="p-4 space-y-3">
        <button
          type="button"
          onClick={onNewChat}
          className="inline-flex w-full items-center justify-center gap-2 rounded-2xl bg-slate-950 px-4 py-3 text-sm font-semibold text-white transition hover:-translate-y-0.5 hover:bg-slate-800 dark:bg-white dark:text-slate-950 dark:hover:bg-slate-100"
        >
          <MessageSquarePlus size={16} />
          New chat
        </button>

        {/* Conversation Search Bar */}
        <div className="relative">
          <span className="absolute inset-y-0 left-0 flex items-center pl-3 text-slate-400">
            <Search size={14} />
          </span>
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search conversations..."
            className="w-full rounded-xl border border-slate-200 bg-slate-50 py-2.5 pl-9 pr-4 text-xs text-slate-950 placeholder-slate-400 outline-none transition focus:border-sky-500/50 focus:bg-white dark:border-slate-800 dark:bg-slate-900 dark:text-white"
          />
        </div>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto px-2 pb-4 space-y-4">
        {filtered.length === 0 ? (
          <div className="mx-2 rounded-2xl border border-dashed border-slate-300 p-4 text-sm text-slate-500 dark:border-slate-700 dark:text-slate-400">
            {searchQuery ? 'No matching conversations.' : 'No conversations yet.'}
          </div>
        ) : (
          <div className="space-y-4">
            {/* Pinned Section */}
            {pinned.length > 0 && (
              <div className="space-y-2">
                <div className="px-3 text-[10px] font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">
                  Pinned Chats
                </div>
                <ul className="space-y-2 px-2">{pinned.map(renderConversationCard)}</ul>
              </div>
            )}

            {/* Pinned Separator */}
            {pinned.length > 0 && unpinned.length > 0 && (
              <div className="border-t border-slate-200/60 dark:border-slate-800/60 mx-4" />
            )}

            {/* Unpinned Section */}
            {unpinned.length > 0 && (
              <div className="space-y-2">
                {pinned.length > 0 && (
                  <div className="px-3 text-[10px] font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">
                    All Chats
                  </div>
                )}
                <ul className="space-y-2 px-2">{unpinned.map(renderConversationCard)}</ul>
              </div>
            )}
          </div>
        )}
      </div>
    </aside>
  )
}
