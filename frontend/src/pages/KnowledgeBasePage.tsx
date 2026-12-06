import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../api/client';
import type { User } from '../types/api';

export function KnowledgeBasePage({ user }: { user: User }) {
  const qc = useQueryClient();
  const { data, isLoading } = useQuery({ queryKey: ['kb'], queryFn: () => api.listKb() });

  const promoteMut = useMutation({
    mutationFn: (id: number) => api.promoteKb(id),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['kb'] }),
  });

  const reindexMut = useMutation({
    mutationFn: () => api.reindexKb(),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['kb'] }),
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Knowledge Base</h2>
          <p className="text-sm text-slate-500">
            Active SAP-style runbooks and human-edited candidate articles awaiting promotion.
          </p>
        </div>
        {user.role === 'admin' && (
          <button
            type="button"
            disabled={reindexMut.isPending}
            onClick={() => reindexMut.mutate()}
            className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          >
            {reindexMut.isPending ? 'Re-indexing...' : 'Re-index Embeddings'}
          </button>
        )}
      </div>

      {reindexMut.isSuccess && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-800">
          Re-indexed {reindexMut.data.reindexed} KB document(s).
        </div>
      )}

      {isLoading && <div className="text-sm text-slate-500">Loading KB documents...</div>}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {data?.items.map((doc) => (
          <div key={doc.id} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="flex items-center gap-2 text-xs">
                  <span className="font-mono font-semibold text-indigo-700">
                    {doc.doc_code ?? `KB-${doc.id}`}
                  </span>
                  <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono">{doc.module}</span>
                  <span
                    className={`rounded px-1.5 py-0.5 font-semibold uppercase ${
                      doc.status === 'active'
                        ? 'bg-emerald-50 text-emerald-700'
                        : 'bg-amber-50 text-amber-800'
                    }`}
                  >
                    {doc.status}
                  </span>
                </div>
                <h3 className="mt-1 font-semibold text-slate-900">{doc.title}</h3>
              </div>

              {user.role === 'admin' && doc.status === 'candidate' && (
                <button
                  type="button"
                  onClick={() => promoteMut.mutate(doc.id)}
                  className="rounded-lg bg-indigo-600 px-3 py-1 text-xs font-semibold text-white hover:bg-indigo-700"
                >
                  Promote to Active
                </button>
              )}
            </div>
            <p className="mt-2 line-clamp-4 whitespace-pre-wrap text-xs text-slate-600">
              {doc.content}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
