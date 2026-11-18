export default function PlaceholderPage({ title, children }) {
  return (
    <div>
      <h1 className='text-2xl font-semibold'>{title}</h1>
      <p className='mt-2 max-w-xl text-sm text-muted'>{children}</p>
    </div>
  )
}
