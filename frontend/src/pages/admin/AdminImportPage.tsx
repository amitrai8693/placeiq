import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, Download, FileSpreadsheet, History, Upload } from 'lucide-react';
import { Badge, Button, Card, FileUpload, Skeleton, Table, Column } from '../../components/ui';
import { apiFetch, getApiBase } from '../../lib/api';
import { useToast } from '../../context/ToastContext';

interface RosterPreviewResponse {
  dry_run: boolean;
  total_rows: number;
  valid_rows: number;
  new_count?: number;
  update_count?: number;
  duplicate_count?: number;
  invalid_count?: number;
  inserted_count?: number;
  updated_count?: number;
  unchanged_count?: number;
  error_count?: number;
  batch_counts: Record<string, number>;
  errors: Array<{ row: number; reason: string }>;
}

interface ImportHistoryRow {
  id: number;
  imported_by_name: string;
  filename: string;
  total_rows: number;
  inserted_count: number;
  updated_count: number;
  error_count: number;
  batch_counts: Record<string, number>;
  status: string;
  created_at: string;
}

export const AdminImportPage: React.FC = () => {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<RosterPreviewResponse | null>(null);
  const [commitResult, setCommitResult] = useState<RosterPreviewResponse | null>(null);

  const { data: history = [], isLoading: histLoading } = useQuery<ImportHistoryRow[]>({
    queryKey: ['admin-import-history'],
    queryFn: () => apiFetch<ImportHistoryRow[]>('/tpo/students/import-history'),
  });

  const runImportApi = async (confirm: boolean) => {
    if (!csvFile) throw new Error('Please choose a roster CSV file first.');
    const fd = new FormData();
    fd.append('file', csvFile);
    const token = localStorage.getItem('placeiq_access_token');
    const res = await fetch(`${getApiBase()}/tpo/students/import?confirm=${confirm}`, {
      method: 'POST',
      credentials: 'include',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: fd,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ message: 'Import failed' }));
      throw new Error(err.message || 'Import failed');
    }
    return res.json() as Promise<RosterPreviewResponse>;
  };

  const previewMut = useMutation({
    mutationFn: () => runImportApi(false),
    onSuccess: (res) => {
      setPreview(res);
      setCommitResult(null);
      showToast(`Preview ready: ${res.valid_rows} valid rows across batches A–E.`, 'info');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const commitMut = useMutation({
    mutationFn: () => runImportApi(true),
    onSuccess: (res) => {
      setCommitResult(res);
      setPreview(null);
      qc.invalidateQueries({ queryKey: ['admin-import-history'] });
      qc.invalidateQueries({ queryKey: ['admin-students'] });
      qc.invalidateQueries({ queryKey: ['admin-batches'] });
      qc.invalidateQueries({ queryKey: ['admin-analytics'] });
      showToast(
        `Committed roster: ${res.inserted_count} inserted, ${res.updated_count} updated, ${res.unchanged_count} unchanged.`,
        'success'
      );
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const downloadErrorReport = (errors: Array<{ row: number; reason: string }>) => {
    const lines = ['row,reason', ...errors.map((e) => `${e.row},"${e.reason.replace(/"/g, '""')}"`)];
    const blob = new Blob([lines.join('\n')], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'roster_import_errors.csv';
    a.click();
    URL.revokeObjectURL(url);
  };

  const historyCols: Column<ImportHistoryRow>[] = [
    {
      key: 'when',
      header: 'When',
      render: (r) => <span className="text-xs">{new Date(r.created_at).toLocaleString()}</span>,
    },
    { key: 'who', header: 'Imported By', render: (r) => <span className="font-bold text-xs">{r.imported_by_name}</span> },
    { key: 'file', header: 'File', render: (r) => <span className="text-xs font-mono">{r.filename}</span> },
    {
      key: 'counts',
      header: 'Inserted / Updated / Errors',
      render: (r) => (
        <div className="flex flex-wrap gap-1.5">
          <Badge variant="success">+{r.inserted_count}</Badge>
          <Badge variant="neutral">~{r.updated_count}</Badge>
          <Badge variant={r.error_count > 0 ? 'danger' : 'neutral'}>{r.error_count} err</Badge>
        </div>
      ),
    },
    {
      key: 'batches',
      header: 'Batch Split',
      render: (r) => (
        <span className="text-xs font-mono">
          {['A', 'B', 'C', 'D', 'E'].map((d) => `${d}:${r.batch_counts?.[d] ?? 0}`).join(' ')}
        </span>
      ),
    },
  ];

  const activeReport = commitResult || preview;

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-display font-extrabold">MCA FY Roster Import</h1>
          <p className="text-sm text-muted mt-1">
            Privacy-safe importer: drops parents&apos; names, derives display_name from first two words, and hashes full name with server salt.
          </p>
        </div>
        <Badge variant="highlight">Dry-Run Preview + Upsert</Badge>
      </div>

      <Card warm className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-display font-extrabold flex items-center gap-2">
            <FileSpreadsheet className="w-5 h-5 text-accent" /> Upload Roster CSV
          </h2>
          <span className="text-xs font-mono bg-surface px-2.5 py-1 rounded-lg nb-border">
            Columns: roll_no, name_on_sheet, batch (A–E)
          </span>
        </div>

        <FileUpload
          accept=".csv"
          label="Drag & Drop Roster CSV"
          helperText="Run Dry-Run Preview first to inspect batch counts (A–E) before committing."
          onFileSelect={(f) => {
            setCsvFile(f);
            setPreview(null);
            setCommitResult(null);
          }}
        />

        <div className="flex flex-wrap gap-3">
          <Button
            variant="secondary"
            disabled={!csvFile}
            loading={previewMut.isPending}
            onClick={() => previewMut.mutate()}
            icon={<Upload className="w-4 h-4" />}
          >
            Preview Import (Dry Run)
          </Button>
          {preview && (
            <Button
              variant="primary"
              loading={commitMut.isPending}
              onClick={() => commitMut.mutate()}
              icon={<CheckCircle2 className="w-4 h-4" />}
            >
              Confirm &amp; Commit Roster
            </Button>
          )}
        </div>

        {activeReport && (
          <div className="p-4 rounded-card bg-surface nb-border flex flex-col gap-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="font-display font-extrabold text-base">
                {activeReport.dry_run ? 'Dry-Run Preview Summary' : 'Committed Import Summary'}
              </div>
              <Badge variant={activeReport.dry_run ? 'highlight' : 'success'}>
                {activeReport.dry_run ? 'Not Committed Yet' : 'Committed'}
              </Badge>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
              {['A', 'B', 'C', 'D', 'E'].map((div) => (
                <div key={div} className="p-2.5 rounded-lg bg-surface-warm nb-border text-center">
                  <div className="text-xs font-bold text-muted">Batch {div}</div>
                  <div className="text-xl font-display font-extrabold">{activeReport.batch_counts[div] ?? 0}</div>
                </div>
              ))}
            </div>

            <div className="flex flex-wrap gap-2">
              {activeReport.dry_run ? (
                <>
                  <Badge variant="success">New: {activeReport.new_count}</Badge>
                  <Badge variant="neutral">Existing / Update: {activeReport.update_count}</Badge>
                  <Badge variant={activeReport.duplicate_count ? 'warning' : 'neutral'}>
                    Duplicates: {activeReport.duplicate_count}
                  </Badge>
                  <Badge variant={activeReport.invalid_count ? 'danger' : 'neutral'}>
                    Invalid: {activeReport.invalid_count}
                  </Badge>
                </>
              ) : (
                <>
                  <Badge variant="success">Inserted: {activeReport.inserted_count}</Badge>
                  <Badge variant="neutral">Updated: {activeReport.updated_count}</Badge>
                  <Badge variant="neutral">Unchanged: {activeReport.unchanged_count}</Badge>
                  <Badge variant={activeReport.error_count ? 'danger' : 'neutral'}>
                    Errors: {activeReport.error_count}
                  </Badge>
                </>
              )}
            </div>

            {activeReport.errors && activeReport.errors.length > 0 && (
              <div className="flex flex-col gap-2 pt-2 border-t border-ink/15">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-danger">Validation Errors ({activeReport.errors.length})</span>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => downloadErrorReport(activeReport.errors)}
                    icon={<Download className="w-3.5 h-3.5" />}
                  >
                    Download Error CSV
                  </Button>
                </div>
                <ul className="text-xs text-danger list-disc pl-5 max-h-40 overflow-y-auto">
                  {activeReport.errors.slice(0, 20).map((e, i) => (
                    <li key={i}>
                      Row {e.row}: {e.reason}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </Card>

      <div className="flex flex-col gap-3">
        <h2 className="text-xl font-display font-extrabold flex items-center gap-2">
          <History className="w-5 h-5 text-accent" /> Import History
        </h2>
        {histLoading ? (
          <Skeleton className="h-48 w-full" />
        ) : (
          <Table data={history} columns={historyCols} keyExtractor={(r) => r.id} pageSize={10} />
        )}
      </div>
    </div>
  );
};
