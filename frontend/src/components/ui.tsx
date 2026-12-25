import { Slot } from '@radix-ui/react-slot'
import { cva, type VariantProps } from 'class-variance-authority'
import { clsx, type ClassValue } from 'clsx'
import { ArrowDownUp, CircleAlert, Inbox } from 'lucide-react'
import { type ButtonHTMLAttributes, type ReactNode, useState } from 'react'
import { twMerge } from 'tailwind-merge'

export const cx = (...classes: ClassValue[]) => twMerge(clsx(classes))
const button = cva('button', { variants: { variant: {
  primary: 'button-primary', secondary: 'button-secondary', ghost: 'button-ghost', destructive: 'button-danger',
}, size: { default: '', small: 'button-small', icon: 'button-icon' } }, defaultVariants: { variant: 'secondary', size: 'default' } })

export function Button({ asChild, variant, size, className, ...props }: ButtonHTMLAttributes<HTMLButtonElement>
  & VariantProps<typeof button> & { asChild?: boolean }) {
  const Component = asChild ? Slot : 'button'
  return <Component className={cx(button({ variant, size }), className)} {...props}/>
}
export function PageHeading({ title, description, children }: { title: string; description: string; children?: ReactNode }) {
  return <header className="page-heading"><div><h1>{title}</h1><p>{description}</p></div>{children && <div className="actions">{children}</div>}</header>
}
export function Panel({ title, description, action, children, className }: {
  title?: string; description?: string; action?: ReactNode; children: ReactNode; className?: string
}) {
  return <section className={cx('panel', className)}>
    {(title || action) && <header className="panel-heading"><div>{title && <h2>{title}</h2>}{description && <p>{description}</p>}</div>{action}</header>}
    {children}
  </section>
}
export function Empty({ title, details, children }: { title: string; details?: string; children?: ReactNode }) {
  return <div className="empty"><span className="empty-icon"><Inbox size={20}/></span><strong>{title}</strong>
    {details && <p>{details}</p>}{children}</div>
}
export function ErrorNotice({ error }: { error: string }) {
  return <p className="notice notice-error" role="alert"><CircleAlert size={16}/>{error}</p>
}
export function Skeleton() {
  return <div className="skeletons" role="status" aria-label="Loading"><div/><div/><div/></div>
}
export function Field({ label, children }: { label: string; children: ReactNode }) {
  return <label className="field"><span>{label}</span>{children}</label>
}
export function Badge({ children, tone = 'neutral' }: { children: ReactNode; tone?: string }) {
  return <span className={`badge badge-${tone}`}>{children}</span>
}
export function DataTable({ columns, rows, sortable = false }: {
  columns: string[]; rows: ReactNode[][]; sortable?: boolean
}) {
  const [sort, setSort] = useState<{ index: number; ascending: boolean }>()
  const ordered = sortable && sort ? [...rows].sort((left, right) => {
    const a = left[sort.index]
    const b = right[sort.index]
    const difference = typeof a === 'number' && typeof b === 'number' ? a - b :
      String(a ?? '').localeCompare(String(b ?? ''))
    return sort.ascending ? difference : -difference
  }) : rows
  return <div className="table-scroll" role="region" aria-label="Scrollable data table" tabIndex={0}><table><thead><tr>{columns.map((column, index) => <th key={column} scope="col"
    aria-sort={sortable && sort?.index === index ? sort.ascending ? 'ascending' : 'descending' : undefined}>
    {sortable ? <button type="button" className="icon-clean" onClick={() => setSort({
      index, ascending: sort?.index === index ? !sort.ascending : true,
    })}>{column}<ArrowDownUp size={12}/></button> : column}
  </th>)}</tr></thead><tbody>{ordered.map((row, i) => <tr key={i}>{row.map((cell, j) => <td key={j}>{cell ?? '—'}</td>)}</tr>)}</tbody></table></div>
}
