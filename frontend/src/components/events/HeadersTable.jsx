export default function HeadersTable({ headers }) {
  const entries = Object.entries(headers || {})
  if (entries.length === 0) return <p className='text-sm text-muted'>No headers stored.</p>
  return (
    <div className='overflow-x-auto rounded-xl border border-line'>
      <table className='w-full text-left text-sm'>
        <caption className='sr-only'>Stored request headers (credentials and signatures are never stored)</caption>
        <thead className='bg-surface text-muted'>
          <tr>
            <th scope='col' className='px-4 py-2 font-medium'>Header</th>
            <th scope='col' className='px-4 py-2 font-medium'>Value</th>
          </tr>
        </thead>
        <tbody>
          {entries.map(([name, value]) => (
            <tr key={name} className='border-t border-line'>
              <th scope='row' className='px-4 py-2 font-mono text-xs font-normal text-muted'>{name}</th>
              <td className='break-all px-4 py-2 font-mono text-xs'>{value}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
