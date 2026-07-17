export function LoadingDots() {
  return (
    <span className="inline-flex items-center gap-1.5" aria-label="Loading">
      <span className="h-2 w-2 animate-[pulse_1s_ease-in-out_infinite] rounded-full bg-sky-400" />
      <span className="h-2 w-2 animate-[pulse_1s_ease-in-out_150ms_infinite] rounded-full bg-sky-400" />
      <span className="h-2 w-2 animate-[pulse_1s_ease-in-out_300ms_infinite] rounded-full bg-sky-400" />
    </span>
  )
}
