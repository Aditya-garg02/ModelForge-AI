import { CheckCircle2, X } from 'lucide-react'
import { createContext, type ReactNode, useContext, useState } from 'react'

const ToastContext = createContext<(text: string) => void>(() => {})
export const useToast = () => useContext(ToastContext)

export function ToastProvider({ children }: { children: ReactNode }) {
  const [messages, setMessages] = useState<{ id: string; text: string }[]>([])
  function show(text: string) {
    const id = crypto.randomUUID()
    setMessages((current) => [...current.slice(-2), { id, text }])
    setTimeout(() => setMessages((current) => current.filter((message) => message.id !== id)), 4500)
  }
  return <ToastContext.Provider value={show}>{children}<div className="toasts" aria-live="polite">
    {messages.map(({ id, text }) => <div className="toast" key={id}><CheckCircle2 size={17}/>{text}
      <button className="icon-clean" aria-label="Dismiss notification" onClick={() => setMessages((current) => current.filter((m) => m.id !== id))}><X size={16}/></button>
    </div>)}</div></ToastContext.Provider>
}
