import React, { useMemo, useState } from 'react';
import { ArrowDown, ArrowUp, ArrowUpDown } from 'lucide-react';

export default function DataTable({
  caption,
  columns,
  data,
  emptyMessage = 'No records found.',
  keyField = 'id',
}) {
  const [sortKey, setSortKey] = useState(null);
  const [sortDir, setSortDir] = useState('ascending');

  const collator = useMemo(
    () => new Intl.Collator(undefined, { numeric: true, sensitivity: 'base' }),
    []
  );

  const sortedData = useMemo(() => {
    if (!sortKey) return data;
    const col = columns.find((c) => c.key === sortKey);
    const factor = sortDir === 'ascending' ? 1 : -1;
    return [...data].sort((a, b) => {
      const va = col?.sortValue ? col.sortValue(a) : a[sortKey];
      const vb = col?.sortValue ? col.sortValue(b) : b[sortKey];
      if (typeof va === 'number' && typeof vb === 'number') {
        return factor * (va - vb);
      }
      return factor * collator.compare(String(va ?? ''), String(vb ?? ''));
    });
  }, [data, sortKey, sortDir, columns, collator]);

  const handleSort = (key) => {
    if (sortKey === key) {
      setSortDir((d) => (d === 'ascending' ? 'descending' : 'ascending'));
    } else {
      setSortKey(key);
      setSortDir('ascending');
    }
  };

  return (
    <div className="rounded-xl border border-slate-200 bg-white shadow-xs overflow-hidden">
      <div
        tabIndex={0}
        role="region"
        aria-label={caption || 'Data table'}
        className="overflow-x-auto"
      >
        <table className="w-full text-left border-collapse text-sm">
          {caption && <caption className="sr-only">{caption}</caption>}
          <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase tracking-wider">
            <tr>
              {columns.map((col) => {
                const isSorted = sortKey === col.key;
                return (
                  <th
                    key={col.key}
                    scope="col"
                    aria-sort={isSorted ? sortDir : undefined}
                    className={`whitespace-nowrap ${col.sortable ? 'p-0' : 'px-4 py-3'} ${col.headerClassName || ''}`}
                  >
                    {col.sortable ? (
                      <button
                        type="button"
                        aria-description="Sortable"
                        onClick={() => handleSort(col.key)}
                        className="w-full px-4 py-3 flex items-center gap-1.5 text-left font-semibold uppercase tracking-wider hover:bg-slate-100/80 focus-visible:outline-2 focus-visible:outline-blue-600"
                      >
                        <span>{col.label}</span>
                        {isSorted ? (
                          sortDir === 'ascending' ? (
                            <ArrowUp className="w-3.5 h-3.5 text-blue-600" aria-hidden="true" />
                          ) : (
                            <ArrowDown className="w-3.5 h-3.5 text-blue-600" aria-hidden="true" />
                          )
                        ) : (
                          <ArrowUpDown className="w-3.5 h-3.5 text-slate-400" aria-hidden="true" />
                        )}
                      </button>
                    ) : (
                      col.label
                    )}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 text-slate-700">
            {sortedData.length === 0 ? (
              <tr>
                <td colSpan={columns.length} className="px-4 py-8 text-center text-slate-500">
                  {emptyMessage}
                </td>
              </tr>
            ) : (
              sortedData.map((row, idx) => (
                <tr key={row[keyField] ?? idx} className="hover:bg-slate-50/70 transition-colors">
                  {columns.map((col) => (
                    <td key={col.key} className={`px-4 py-3 align-middle ${col.cellClassName || ''}`}>
                      {col.render ? col.render(row) : row[col.key] ?? '-'}
                    </td>
                  ))}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
