import React from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BarChart3,
  Bot,
  Briefcase,
  CheckCircle2,
  FileSearch,
  GraduationCap,
  Moon,
  Sparkles,
  Sun,
  Target,
} from 'lucide-react';
import { Badge, Button, Card, StatCard } from '../components/ui';
import { useAccessibility } from '../context/AccessibilityContext';
import { useAuth } from '../context/AuthContext';

export const LandingPage: React.FC = () => {
  const { settings, toggleTheme } = useAccessibility();
  const { user } = useAuth();

  const dashboardPath =
    user?.role === 'ADMIN'
      ? '/admin-panel'
      : user?.role === 'TPO'
      ? '/tpo'
      : '/dashboard';

  return (
    <div className="min-h-screen text-ink">
      <header className="sticky top-0 z-20 bg-surface border-b-2 border-ink px-4 sm:px-8 py-3.5">
        <div className="max-w-7xl mx-auto flex items-center justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <div className="w-10 h-10 rounded-[12px] bg-accent text-white nb-border nb-shadow-sm flex items-center justify-center">
              <GraduationCap className="w-5 h-5" />
            </div>
            <span className="font-display font-extrabold text-xl">PlaceIQ</span>
            <Badge variant="highlight" className="hidden sm:inline-flex">
              Campus AI OS
            </Badge>
          </div>
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle color theme"
              className="min-w-[44px] min-h-[44px] rounded-[14px] bg-surface-warm nb-interactive flex items-center justify-center"
            >
              {settings.theme === 'dark' ? <Sun className="w-5 h-5" /> : <Moon className="w-5 h-5" />}
            </button>
            {user ? (
              <Link to={dashboardPath}>
                <Button variant="primary" icon={<ArrowRight className="w-4 h-4" />}>
                  Go to Dashboard
                </Button>
              </Link>
            ) : (
              <>
                <Link to="/login">
                  <Button variant="secondary">Sign In</Button>
                </Link>
                <Link to="/register">
                  <Button variant="primary">Student Registration</Button>
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 sm:px-8 py-10 sm:py-16 flex flex-col gap-12">
        <section className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
          <div className="lg:col-span-7 flex flex-col gap-5">
            <div className="inline-flex w-fit">
              <Badge variant="accent">AI Career Intelligence & Placement Prediction</Badge>
            </div>
            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-display font-extrabold leading-[1.05]">
              Predict Placements.
              <br />
              <span className="inline-block bg-highlight text-[#111111] px-2.5 py-0.5 nb-border nb-shadow-sm mt-1">
                Close Skill Gaps.
              </span>{' '}
              Win Drives.
            </h1>
            <p className="text-base sm:text-lg text-muted max-w-2xl leading-relaxed">
              PlaceIQ unifies explainable Placement Prediction, NLP resume ATS analysis, personalized weekly roadmaps, mock AI interviews, and live campus drive orchestration for Students, TPOs, and Recruiters.
            </p>
            <div className="flex flex-wrap gap-3 pt-1">
              <Link to="/login">
                <Button size="lg" variant="primary" icon={<ArrowRight className="w-5 h-5" />}>
                  Launch Portal
                </Button>
              </Link>
              <Link to="/register">
                <Button size="lg" variant="highlight">
                  Claim MCA FY Roll No
                </Button>
              </Link>
            </div>
          </div>

          <div className="lg:col-span-5 grid grid-cols-2 gap-4">
            <StatCard
              label="Prediction Accuracy"
              value="91.4%"
              delta="ROC-AUC 0.94"
              deltaTone="positive"
              highlight
              icon={<Sparkles className="w-4 h-4" />}
            />
            <StatCard
              label="Training Rows"
              value="1,000+"
              delta="Fairness Audited"
              icon={<BarChart3 className="w-4 h-4" />}
            />
            <StatCard
              label="ATS Resume Engine"
              value="< 2s"
              delta="PDF + DOCX"
              icon={<FileSearch className="w-4 h-4" />}
            />
            <StatCard
              label="Portals"
              value="3 Roles"
              delta="RBAC Protected"
              accent
              icon={<Briefcase className="w-4 h-4" />}
            />
          </div>
        </section>

        <section className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <Card interactive>
            <div className="w-11 h-11 rounded-[14px] bg-highlight text-[#111111] nb-border nb-shadow-sm flex items-center justify-center mb-4">
              <Target className="w-5 h-5" />
            </div>
            <h2 className="text-xl font-display font-extrabold mb-2">Student Intelligence</h2>
            <p className="text-sm text-muted mb-4">
              Live placement probability with SHAP drivers, What-If simulator, ATS resume builder & analyzer, skill gap radar, AI mock interviews, and timed quizzes.
            </p>
            <ul className="text-xs font-semibold flex flex-col gap-1.5">
              <li className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-success shrink-0" /> Explainable Placement Prediction Simulator
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-success shrink-0" /> Semantic JD Match & Week-by-Week Roadmap
              </li>
            </ul>
          </Card>

          <Card interactive>
            <div className="w-11 h-11 rounded-[14px] bg-accent text-white nb-border nb-shadow-sm flex items-center justify-center mb-4">
              <BarChart3 className="w-5 h-5" />
            </div>
            <h2 className="text-xl font-display font-extrabold mb-2">TPO / Placement Cell</h2>
            <p className="text-sm text-muted mb-4">
              Campus analytics, ML-powered at-risk student interventions, one-click drive eligibility matching, CSV bulk import with error validation, and Excel/PDF reports.
            </p>
            <ul className="text-xs font-semibold flex flex-col gap-1.5">
              <li className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-success shrink-0" /> Auto-Notify Eligible Students on Drive Creation
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-success shrink-0" /> Live ML Retraining & Audit Logs
              </li>
            </ul>
          </Card>

          <Card interactive>
            <div className="w-11 h-11 rounded-[14px] bg-surface-warm text-ink nb-border nb-shadow-sm flex items-center justify-center mb-4">
              <Bot className="w-5 h-5" />
            </div>
            <h2 className="text-xl font-display font-extrabold mb-2">Recruiter Portal</h2>
            <p className="text-sm text-muted mb-4">
              Post roles with eligibility rules, view AI match-ranked eligible candidates, manage interview rounds, and communicate status updates instantly.
            </p>
            <ul className="text-xs font-semibold flex flex-col gap-1.5">
              <li className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-success shrink-0" /> AI Match Score Candidate Ranking
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-success shrink-0" /> Privacy-Scoped Talent Discovery
              </li>
            </ul>
          </Card>
        </section>
      </main>
    </div>
  );
};
