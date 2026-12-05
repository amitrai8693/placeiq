import React, { useEffect, useState } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { Bar, BarChart, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { AlertTriangle, CheckCircle2, Gauge, Lock, RotateCcw, ShieldCheck, Sliders } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Badge, Button, Card, ProgressRing, Skeleton } from '../../components/ui';
import { apiFetch } from '../../lib/api';

interface ShapFactor {
  feature: string;
  label: string;
  value: number;
  impact: number;
  direction: 'positive' | 'negative';
}

interface ModelMetadata {
  model_version: string;
  winning_model: string;
  training_rows: number;
  fairness_note: string;
  cv_comparison: Array<{
    model: string;
    cv_f1: number;
    cv_roc_auc: number;
    cv_accuracy: number;
  }>;
}

interface PredictionResponse {
  locked?: boolean;
  ml_missing?: string[];
  completeness_pct?: number;
  probability: number;
  risk_level: 'Low' | 'Medium' | 'High' | 'Locked';
  predicted_package_band: string;
  estimated_lpa: number;
  factors: ShapFactor[];
  model_version: string;
  winning_model: string;
  features: Record<string, number>;
  metadata?: ModelMetadata;
}

export const PredictionPage: React.FC = () => {
  const { data: baseline, isLoading } = useQuery<PredictionResponse>({
    queryKey: ['student-prediction'],
    queryFn: () => apiFetch<PredictionResponse>('/predictions/me'),
  });

  const [simFeatures, setSimFeatures] = useState<Record<string, number> | null>(null);
  const [simResult, setSimResult] = useState<PredictionResponse | null>(null);

  useEffect(() => {
    if (baseline && !simFeatures) {
      setSimFeatures({ ...baseline.features });
      setSimResult(baseline);
    }
  }, [baseline, simFeatures]);

  const simMut = useMutation({
    mutationFn: (feats: Record<string, number>) =>
      apiFetch<PredictionResponse>('/predictions/simulate', {
        method: 'POST',
        body: JSON.stringify(feats),
      }),
    onSuccess: (data) => setSimResult(data),
  });

  const handleSliderChange = (key: string, val: number) => {
    if (!simFeatures) return;
    const next = { ...simFeatures, [key]: val };
    setSimFeatures(next);
    simMut.mutate(next);
  };

  const resetSim = () => {
    if (!baseline) return;
    setSimFeatures({ ...baseline.features });
    setSimResult(baseline);
  };

  if (isLoading || !baseline || !simResult || !simFeatures) {
    return (
      <div className="flex flex-col gap-5">
        <Skeleton className="h-32 w-full" />
        <Skeleton className="h-96 w-full" />
      </div>
    );
  }

  if (baseline.locked) {
    return (
      <div className="flex flex-col gap-6 max-w-2xl">
        <div>
          <h1 className="text-3xl font-display font-extrabold">ML Placement Predictor</h1>
          <p className="text-sm text-muted mt-1">
            Complete the minimum profile fields to unlock explainable placement predictions.
          </p>
        </div>
        <Card warm className="flex flex-col gap-4">
          <div className="flex items-center gap-3">
            <div className="w-12 h-12 rounded-[14px] bg-accent text-white nb-border flex items-center justify-center shrink-0">
              <Lock className="w-6 h-6" />
            </div>
            <div>
              <h2 className="text-xl font-display font-extrabold">Prediction Locked Until Profile Ready</h2>
              <p className="text-xs text-muted">
                Current completeness: {baseline.completeness_pct ?? 0}%. Fill the required baseline items below:
              </p>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            {(baseline.ml_missing || []).map((item) => (
              <Badge key={item} variant="warning">
                Required: {item}
              </Badge>
            ))}
          </div>
          <div>
            <Link to="/student/profile">
              <Button variant="primary">Go to Profile &amp; Skills</Button>
            </Link>
          </div>
        </Card>
      </div>
    );
  }

  const riskVariant =
    simResult.risk_level === 'Low'
      ? 'success'
      : simResult.risk_level === 'Medium'
      ? 'warning'
      : 'danger';

  const shapChartData = simResult.factors.map((f) => ({
    name: f.label,
    impact: Number(f.impact.toFixed(3)),
    direction: f.direction,
  }));

  const delta = Number((simResult.probability - baseline.probability).toFixed(1));

  const sliders: Array<{
    key: string;
    label: string;
    min: number;
    max: number;
    step: number;
  }> = [
    { key: 'cgpa', label: 'CGPA', min: 5.0, max: 10.0, step: 0.1 },
    { key: 'backlogs', label: 'Active Backlogs', min: 0, max: 5, step: 1 },
    { key: 'projects_count', label: 'Projects Count', min: 0, max: 8, step: 1 },
    { key: 'internships_count', label: 'Internships', min: 0, max: 4, step: 1 },
    { key: 'certifications_count', label: 'Certifications', min: 0, max: 8, step: 1 },
    { key: 'skills_count', label: 'Verified Skills', min: 1, max: 18, step: 1 },
    { key: 'aptitude_avg', label: 'Aptitude Quiz Avg (%)', min: 20, max: 100, step: 1 },
    { key: 'coding_avg', label: 'Coding / DSA Avg (%)', min: 20, max: 100, step: 1 },
    { key: 'communication_score', label: 'Mock Interview (1–10)', min: 2, max: 10, step: 0.5 },
  ];

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-display font-extrabold">ML Placement Predictor & What-If Simulator</h1>
          <p className="text-sm text-muted mt-1">
            Explainable placement readiness using {baseline.winning_model} ({baseline.model_version}) + SHAP attributions.
          </p>
        </div>
        <Badge variant="highlight">SHAP Explainable AI</Badge>
      </div>

      {/* Top Metrics */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card warm className="lg:col-span-5 flex flex-col items-center justify-center text-center gap-4">
          <ProgressRing
            value={simResult.probability}
            size={156}
            strokeWidth={14}
            label="Placement Prob"
            color={
              simResult.risk_level === 'Low'
                ? 'var(--color-success)'
                : simResult.risk_level === 'Medium'
                ? 'var(--color-warning)'
                : 'var(--color-accent)'
            }
          />
          <div className="flex flex-wrap items-center justify-center gap-2">
            <Badge variant={riskVariant}>
              {simResult.risk_level === 'Low' ? (
                <CheckCircle2 className="w-3.5 h-3.5" />
              ) : (
                <AlertTriangle className="w-3.5 h-3.5" />
              )}
              {simResult.risk_level} Risk
            </Badge>
            <Badge variant="highlight">Est. Band: {simResult.predicted_package_band}</Badge>
            {delta !== 0 && (
              <Badge variant={delta > 0 ? 'success' : 'danger'}>
                What-If Delta: {delta > 0 ? `+${delta}%` : `${delta}%`}
              </Badge>
            )}
          </div>
          <p className="text-xs text-muted max-w-sm">
            Baseline from your saved profile: <strong>{baseline.probability}%</strong>. Adjust the What-If sliders to simulate improvements live.
          </p>
        </Card>

        {/* SHAP Drivers */}
        <Card className="lg:col-span-7">
          <h2 className="text-lg font-display font-extrabold mb-1 flex items-center gap-2">
            <Gauge className="w-5 h-5 text-accent" /> Top Positive & Negative SHAP Factors
          </h2>
          <p className="text-xs text-muted mb-4">
            Green bars push your placement odds upward; crimson bars pull your score down.
          </p>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={shapChartData} layout="vertical" margin={{ left: 30, right: 20 }}>
                <XAxis type="number" />
                <YAxis type="category" dataKey="name" width={145} tick={{ fontSize: 12 }} />
                <Tooltip />
                <ReferenceLine x={0} stroke="#111111" strokeWidth={2} />
                <Bar dataKey="impact" radius={[4, 4, 4, 4]}>
                  {shapChartData.map((entry, index) => (
                    <Cell
                      key={`cell-${index}`}
                      fill={entry.impact >= 0 ? '#15803D' : '#C8173F'}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Live What-If Simulator */}
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <h2 className="text-xl font-display font-extrabold flex items-center gap-2">
              <Sliders className="w-5 h-5 text-accent" /> Live What-If Simulator
            </h2>
            <p className="text-xs text-muted">
              Drag any slider to test how raising CGPA, adding a project, or clearing backlogs changes your predicted probability.
            </p>
          </div>
          <Button variant="secondary" size="sm" onClick={resetSim} icon={<RotateCcw className="w-4 h-4" />}>
            Reset to Profile
          </Button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {sliders.map((sl) => (
            <div key={sl.key} className="p-3.5 rounded-card bg-surface-warm nb-border flex flex-col gap-2">
              <div className="flex items-center justify-between text-xs font-display font-bold">
                <label htmlFor={`slider-${sl.key}`}>{sl.label}</label>
                <span className="px-2 py-0.5 rounded-pill bg-highlight text-[#111111] nb-border">
                  {simFeatures[sl.key]}
                </span>
              </div>
              <input
                id={`slider-${sl.key}`}
                type="range"
                min={sl.min}
                max={sl.max}
                step={sl.step}
                value={simFeatures[sl.key]}
                onChange={(e) => handleSliderChange(sl.key, Number(e.target.value))}
                className="w-full accent-[#C8173F] cursor-pointer"
              />
            </div>
          ))}
        </div>
      </Card>

      {/* Model Card & CV Benchmarks */}
      {baseline.metadata && (
        <Card warm>
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <h2 className="text-lg font-display font-extrabold flex items-center gap-2">
              <ShieldCheck className="w-5 h-5 text-success" /> Model Card & Fairness Audit
            </h2>
            <Badge variant="neutral">{baseline.metadata.training_rows} training records</Badge>
          </div>
          <p className="text-xs text-muted mb-4">{baseline.metadata.fairness_note}</p>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            {baseline.metadata.cv_comparison.map((row) => (
              <div
                key={row.model}
                className={`p-3.5 rounded-card nb-border ${
                  row.model === baseline.winning_model ? 'bg-highlight text-[#111111]' : 'bg-surface'
                }`}
              >
                <div className="font-display font-extrabold text-sm flex items-center justify-between">
                  <span>{row.model}</span>
                  {row.model === baseline.winning_model && <Badge variant="accent">Active</Badge>}
                </div>
                <div className="text-xs mt-1.5 font-semibold">
                  CV F1: {row.cv_f1} · ROC-AUC: {row.cv_roc_auc} · Acc: {row.cv_accuracy}
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
};
