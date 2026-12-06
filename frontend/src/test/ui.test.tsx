import { useState } from 'react';
import { describe, it, expect, vi, afterEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { Badge, Button, OtpInput, PasswordPolicyInput, StatCard, Table } from '../components/ui';
import { SourceAttribution, formatDisplayValue } from '../components/timscdr/SourceBadge';
import { TimscdrAboutPlacementPage } from '../pages/common/TimscdrAboutPlacementPage';
import { TimscdrPlacementPage } from '../pages/common/TimscdrPlacementPage';
import { AlumniStoriesPage } from '../pages/common/AlumniStoriesPage';
import { TimscdrActivitiesPage } from '../pages/common/TimscdrActivitiesPage';
import { TimscdrSyncPage } from '../pages/common/TimscdrSyncPage';
import { PredictionPage } from '../pages/student/PredictionPage';
import { StudentOverviewPage } from '../pages/student/StudentOverviewPage';
import { JobsPage } from '../pages/student/JobsPage';
import { ApplicationsPage } from '../pages/student/ApplicationsPage';
import { MockInterviewPage } from '../pages/student/MockInterviewPage';
import { CareerChatbotWidget } from '../components/chat/CareerChatbotWidget';
import { AdminAlumniVideosPanel } from '../components/admin/AdminAlumniVideosPanel';
import { STUDENT_NAV } from '../pages/RoleLayouts';
import {
  extractRecognitionSegments,
  mapMicrophoneError,
  mapSpeechError,
  mergeTranscriptSegment,
} from '../lib/interviewSpeech';
import { ToastProvider } from '../context/ToastContext';
import { AccessibilityProvider, useAccessibility } from '../context/AccessibilityContext';

const A11yProbe = () => {
  const { settings, toggleTheme, toggleHighContrast, toggleLargeText, toggleReduceMotion } =
    useAccessibility();
  return (
    <div>
      <span data-testid="theme">{settings.theme}</span>
      <span data-testid="hc">{String(settings.highContrast)}</span>
      <span data-testid="lt">{String(settings.largeText)}</span>
      <span data-testid="rm">{String(settings.reduceMotion)}</span>
      <button onClick={toggleTheme}>theme</button>
      <button onClick={toggleHighContrast}>hc</button>
      <button onClick={toggleLargeText}>lt</button>
      <button onClick={toggleReduceMotion}>rm</button>
    </div>
  );
};

describe('PlaceIQ Neo-Brutalist UI Components', () => {
  it('renders Button and fires click handler', () => {
    let clicked = false;
    render(<Button onClick={() => (clicked = true)}>Run Check</Button>);
    const btn = screen.getByRole('button', { name: 'Run Check' });
    fireEvent.click(btn);
    expect(clicked).toBe(true);
  });

  it('renders StatCard and Badge variants cleanly', () => {
    render(
      <div>
        <StatCard label="Placement Rate" value="88%" delta="Live" highlight />
        <Badge variant="accent">Active</Badge>
      </div>
    );
    expect(screen.getByText('Placement Rate')).toBeInTheDocument();
    expect(screen.getByText('88%')).toBeInTheDocument();
    expect(screen.getByText('Active')).toBeInTheDocument();
  });

  it('renders sortable paginated Table', () => {
    const rows = [
      { id: 1, name: 'Zara', cgpa: 8.1 },
      { id: 2, name: 'Aarav', cgpa: 9.2 },
    ];
    render(
      <Table
        data={rows}
        keyExtractor={(r) => r.id}
        columns={[
          { key: 'name', header: 'Name', sortable: true, sortValue: (r) => r.name, render: (r) => r.name },
          { key: 'cgpa', header: 'CGPA', sortable: true, sortValue: (r) => r.cgpa, render: (r) => r.cgpa },
        ]}
      />
    );
    expect(screen.getByText('Zara')).toBeInTheDocument();
    expect(screen.getByText('Aarav')).toBeInTheDocument();
  });

  it('toggles all AccessibilityProvider settings and persists attributes', () => {
    render(
      <AccessibilityProvider>
        <A11yProbe />
      </AccessibilityProvider>
    );
    fireEvent.click(screen.getByText('theme'));
    fireEvent.click(screen.getByText('hc'));
    fireEvent.click(screen.getByText('lt'));
    fireEvent.click(screen.getByText('rm'));
    expect(screen.getByTestId('theme').textContent).toBe('dark');
    expect(screen.getByTestId('hc').textContent).toBe('true');
    expect(screen.getByTestId('lt').textContent).toBe('true');
    expect(screen.getByTestId('rm').textContent).toBe('true');
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark');
  });

  it('supports typing and pasting 6 digits in OtpInput', () => {
    const Harness = () => {
      const [code, setCode] = useState('');
      return (
        <div>
          <OtpInput value={code} onChange={setCode} autoFocus={false} />
          <span data-testid="otp-val">{code}</span>
        </div>
      );
    };
    render(<Harness />);
    const d1 = screen.getByLabelText('Digit 1 of 6');
    fireEvent.paste(d1, { clipboardData: { getData: () => '482910' } });
    expect(screen.getByTestId('otp-val').textContent).toBe('482910');
  });

  it('renders live PasswordPolicyInput checklist and strength meter', () => {
    const PwHarness = () => {
      const [pw, setPw] = useState('Alpha123');
      const [cpw, setCpw] = useState('Alpha123');
      return (
        <PasswordPolicyInput
          password={pw}
          onPasswordChange={setPw}
          confirmPassword={cpw}
          onConfirmPasswordChange={setCpw}
          userEmail="amit@gmail.com"
        />
      );
    };
    render(<PwHarness />);
    expect(screen.getByText('Minimum 8 characters')).toBeInTheDocument();
    expect(screen.getByText('One uppercase letter')).toBeInTheDocument();
    expect(screen.getByText('One lowercase letter')).toBeInTheDocument();
    expect(screen.getByText('One number')).toBeInTheDocument();
    expect(screen.getByText('No spaces')).toBeInTheDocument();
    expect(screen.getByText('Special character (optional)')).toBeInTheDocument();
    expect(screen.getByText('Good')).toBeInTheDocument();

    const input = screen.getByLabelText('Password');
    fireEvent.change(input, { target: { value: 'Alpha123!@' } });
    expect(screen.getByText('Strong')).toBeInTheDocument();
    expect(screen.getByText('Passwords do not match.')).toBeInTheDocument();
  });

  it('renders TIMSCDR SourceAttribution and Not Publicly Available fallback cleanly', () => {
    expect(formatDisplayValue(null)).toBe('Not Publicly Available');
    expect(formatDisplayValue(8.5, ' LPA')).toBe('8.5 LPA');
    render(
      <SourceAttribution
        sourceUrl="https://www.timscdrmumbai.in/placement-data/"
        sourceTitle="TIMSCDR Placement Data PDF"
        verificationStatus="verified"
        updatedAt="2026-12-06T00:00:00Z"
      />
    );
    expect(screen.getByText('Verified Official')).toBeInTheDocument();
    const link = screen.getByRole('link', { name: /TIMSCDR Placement Data PDF/i });
    expect(link).toHaveAttribute('href', 'https://www.timscdrmumbai.in/placement-data/');
    expect(link).toHaveAttribute('target', '_blank');
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('renders TIMSCDR Placement, Alumni, Activities, and Sync pages cleanly with mocked APIs', async () => {
    class ResizeObsMock {
      observe() {}
      unobserve() {}
      disconnect() {}
    }
    vi.stubGlobal('ResizeObserver', ResizeObsMock);

    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        let body: unknown = { items: [] };
        if (url.includes('/timscdr/overview')) {
          body = {
            total_cohorts: 11,
            total_cohort_rows: 1676,
            confirmed_placements: 899,
            final_placements: 851,
            internship_only: 48,
            confirmed_recruiters: 283,
            distinguished_alumni_count: 29,
            achievements_count: 14,
            testimonials_count: 12,
            activities_count: 37,
            training_sessions_count: 170,
            documents_count: 12,
            highest_package_display: 'Not Publicly Available',
            average_package_display: 'Not Publicly Available',
            salary_disclosure_note: 'No LPA salary packages published.',
            recruiter_logo_policy: 'Logos alone do not imply hires.',
            last_synced_at: '2026-12-06T00:00:00Z',
          };
        } else if (url.includes('/timscdr/placement-records')) {
          body = {
            total: 1,
            page: 1,
            page_size: 15,
            facets: {
              batches: ['2023-2025'],
              categories: ['Final Placement'],
              top_employers: [{ employer_name: 'Capgemini', count: 55 }],
            },
            items: [
              {
                id: 1,
                batch_label: '2023-2025',
                passing_year: 2025,
                student_name: 'Aarav Sharma',
                discipline: 'Master of Computer Application',
                placement_type: 'On Campus Placement (Final Placement)',
                category: 'Final Placement',
                employer_name: 'Capgemini',
                role_title: 'Not Publicly Available',
                package_display: 'Not Publicly Available',
                source_url: 'https://www.timscdrmumbai.in/pdf/placement/Placement-data-Batch-2023-2025.pdf',
                source_title: 'TIMSCDR Official PDF',
                verification_status: 'verified',
                updated_at: '2026-12-06T00:00:00Z',
              },
            ],
          };
        } else if (url.includes('/timscdr/alumni?')) {
          body = {
            total: 1,
            page: 1,
            page_size: 12,
            facets: {
              passing_years: [2009],
              companies: ['BCCI'],
              designations: ['Performance Analyst'],
              industries: ['Sports'],
            },
            items: [
              {
                id: 12,
                full_name: 'Devraj Raut',
                passing_year: 2009,
                batch_label: 'Class of 2009',
                current_company: 'BCCI',
                current_designation: 'India U-19 Team Cricket Performance Analyst',
                industry: 'Sports',
                category: 'Distinguished Alumni',
                public_profile_url: 'https://www.timscdrmumbai.in/our-distinguished-alumni/',
                image_url: 'https://www.timscdrmumbai.in/images/Alumni/Distinguised_Alumni/imgi_21_Devraj-Raut-2009.jpg',
                bio: 'Featured in TIMSCDR directory.',
                achievements: [],
                source_url: 'https://www.timscdrmumbai.in/our-distinguished-alumni/',
                source_title: 'Distinguished Alumni',
                verification_status: 'verified',
                updated_at: '2026-12-06T00:00:00Z',
              },
            ],
          };
        } else if (url.includes('/timscdr/stories')) {
          body = { achievements: [], testimonials: [] };
        } else if (url.includes('/timscdr/activities')) {
          body = {
            total: 1,
            page: 1,
            page_size: 15,
            academic_years: ['2020-21'],
            items: [
              {
                record_kind: 'training',
                id: 'trn-1',
                title: 'Mock Virtual Interview Sessions',
                category: 'Mock Interview',
                speaker_name: 'Mr. Viral Sangvi',
                organization: 'Nomura India Pvt ltd',
                event_date: '17/08/2020 to 21/08/2020',
                description: 'Mock interview panel',
                source_url: 'https://www.timscdrmumbai.in/pre-placement-training/',
                source_title: 'Pre-Placement Training',
                academic_year: '2020-21',
                verification_status: 'verified',
                updated_at: '2026-12-06T00:00:00Z',
              },
            ],
          };
        } else if (url.includes('/timscdr/sources')) {
          body = {
            pending_review_count: 0,
            sources: [
              {
                id: 1,
                name: 'TIMSCDR Placement Data Archive',
                url: 'https://www.timscdrmumbai.in/placement-data/',
                source_type: 'pdf',
                access_status: 'public_accessible',
                robots_policy: 'Allow: /',
                terms_note: 'Public PDFs',
                sync_enabled: true,
                last_synced_at: '2026-12-06T00:00:00Z',
                last_status: 'synced',
                last_error: '',
                record_count: 910,
              },
            ],
            sync_history: [],
          };
        } else if (url.includes('/timscdr/pending')) {
          body = { total: 0, items: [] };
        } else if (url.includes('/timscdr/about-placement')) {
          body = {
            title: 'About Placement',
            source_url: 'https://www.timscdrmumbai.in/best-mca-college-in-mumbai-for-placements-about-placement/',
            source_title: 'About Placement | TIMSCDR Mumbai MCA Institute',
            collected_at: '2026-12-06T00:00:00Z',
            verification_status: 'verified',
            intro: {
              heading: 'About Placement',
              image_url: 'https://www.timscdrmumbai.in/Placement/MCA00442.JPG',
              image_alt: 'TIMSCDR Excellence',
              description: 'TIMSCDR is renowned among MCA colleges in Mumbai with placement.',
            },
            categories_intro: 'Two categories:',
            categories: [{ number: '01', title: 'Project Training:', description: 'Internship' }],
            cell_roles_intro: 'Placement cell roles:',
            cell_roles: [{ key: 'invite', description: 'Identifying recruiters' }],
            process_intro: 'Steps:',
            process_steps: [{ step: 1, title: 'Pre Placement Talk' }],
            process_notes: ['Eligibility note.'],
            statistics_heading: 'PLACEMENT STATISTICS',
            statistics_accuracy_note: 'Digitized strictly from TIMSCDR official charts.',
            statistics_series: [
              {
                batch: '2023',
                status_note: 'Completed',
                max_salary_lpa: 9.0,
                avg_salary_lpa: 5.2,
                min_salary_lpa: 3.0,
                companies_visited: 50,
                batch_strength: 189,
                internships_placed: 80,
                final_placed: 101,
              },
              {
                batch: '2025',
                status_note: 'In process',
                max_salary_lpa: 10.0,
                avg_salary_lpa: 4.5,
                min_salary_lpa: 4.3,
                companies_visited: 34,
                batch_strength: 189,
                internships_placed: 30,
                final_placed: 60,
              },
            ],
            statistics_graphs: [{ image_url: 'https://www.timscdrmumbai.in/images/Placements/Avg-Salary.jpg', alt: 'Avg Salary Graph' }],
            recruiters_heading: 'Our Prominent Recruiters',
            recruiter_logos: [{ id: 'rec-1', name: 'Recruiter 1', image_url: 'https://www.timscdrmumbai.in/images/Placements/1.webp' }],
          };
        } else if (url.includes('/predictions/me')) {
          body = {
            locked: false,
            ml_missing: [],
            completeness_pct: 90,
            probability: 82,
            risk_level: 'Low',
            predicted_package_band: '6–9 LPA',
            estimated_lpa: 7.4,
            factors: [{ feature: 'cgpa', label: 'CGPA', value: 8.6, impact: 0.42, direction: 'positive' }],
            model_version: 'v1',
            winning_model: 'LogisticRegression',
            features: {
              cgpa: 8.6,
              backlogs: 0,
              projects_count: 0,
              internships_count: 0,
              certifications_count: 0,
              skills_count: 4,
              aptitude_avg: 75,
              coding_avg: 78,
              communication_score: 7.5,
            },
          };
        }
        return new Response(JSON.stringify(body), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      })
    );

    const makeClient = () => new QueryClient({ defaultOptions: { queries: { retry: false } } });

    render(
      <MemoryRouter>
        <QueryClientProvider client={makeClient()}>
          <PredictionPage />
          <TimscdrAboutPlacementPage />
          <TimscdrPlacementPage />
          <AlumniStoriesPage />
          <TimscdrActivitiesPage />
          <TimscdrSyncPage />
        </QueryClientProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Placement Prediction & What-If Simulator')).toBeInTheDocument();
      expect(screen.queryByText(/Model Card & Fairness Audit/i)).not.toBeInTheDocument();
      expect(screen.getByAltText('TIMSCDR Excellence')).toHaveAttribute(
        'src',
        'https://www.timscdrmumbai.in/Placement/MCA00442.JPG'
      );
      expect(screen.getByText('Average Salary Graph (LPA)')).toBeInTheDocument();
      expect(screen.getByText('10.0 LPA')).toBeInTheDocument();
      expect(screen.getByText('Our Prominent Recruiters')).toBeInTheDocument();
      expect(screen.getByText('TIMSCDR Placement Intelligence Hub')).toBeInTheDocument();
      expect(screen.getByText('899')).toBeInTheDocument();
      expect(screen.getByText('Devraj Raut')).toBeInTheDocument();
      expect(screen.getByAltText('Devraj Raut')).toHaveAttribute(
        'src',
        'https://www.timscdrmumbai.in/images/Alumni/Distinguised_Alumni/imgi_21_Devraj-Raut-2009.jpg'
      );
      expect(screen.getByText('Mock Virtual Interview Sessions')).toBeInTheDocument();
      expect(screen.getByText('TIMSCDR Data Sync & Review Center')).toBeInTheDocument();
    });
  });

  it('replaces Portfolio Items with Jobs and Drives and displays applied jobs & drives across sections', async () => {
    let applied = false;
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        let body: unknown = {};
        if (url.includes('/students/me')) {
          body = {
            user_id: 188,
            name: 'Amit Rai',
            display_name: 'Amit Rai',
            email: 'amit@gmail.com',
            roll_no: '1001',
            program: 'MCA',
            year: 'FY',
            batch_division: 'A',
            academic_year: '2026-27',
            semester: 1,
            profile_claimed: true,
            branch: 'MCA',
            passout_year: 2028,
            cgpa: 8.5,
            backlogs: 0,
            tenth_pct: 85,
            twelfth_pct: 84,
            phone: '9999999999',
            github_url: 'https://github.com/amit',
            linkedin_url: 'https://linkedin.com/in/amit',
            target_role: 'Software Development Engineer',
            about: 'Aspiring software engineer building full-stack systems.',
            completeness: { percentage: 85, missing: [], ml_unlocked: true, ml_missing: [] },
            skills: [{ id: 1, skill_id: 1, skill_name: 'Python', category: 'Core', level: 4 }],
            projects: [],
            internships: [],
            certifications: [],
          };
        } else if (url.includes('/predictions/me')) {
          body = {
            locked: false,
            probability: 80,
            risk_level: 'Low',
            predicted_package_band: '6–9 LPA',
          };
        } else if (url.includes('alumni-videos')) {
          body = {
            campus_background_url: 'https://www.timscdrmumbai.in/Infra/Image.jpg.jpeg',
            items: [
              {
                id: 1,
                alumni_name: 'TIMSCDR MCA Alumni Showcase',
                batch_label: 'MCA Program',
                current_company: 'TIMSCDR',
                current_designation: 'Official Alumni Reel',
                video_type: 'mp4',
                video_url: 'https://www.timscdrmumbai.in/images/Carasouel/TIMSCDR-head-web-1.mp4',
                embed_url: 'https://www.timscdrmumbai.in/images/Carasouel/TIMSCDR-head-web-1.mp4',
                poster_url: '',
                background_image_url: 'https://www.timscdrmumbai.in/Infra/Image.jpg.jpeg',
                display_order: 1,
                is_featured: true,
                is_active: true,
                source_url: 'https://www.timscdrmumbai.in/',
                source_title: 'TIMSCDR Official Homepage',
              },
            ],
          };
        } else if (url.includes('/applications') && init?.method === 'POST') {
          applied = true;
          body = {
            id: 101,
            job_id: 11,
            status: 'applied',
            match_score: 88,
            drive: { id: 11, drive_date: '2027-01-15T10:00:00Z', mode: 'On-Campus' },
          };
        } else if (url.includes('/applications/me')) {
          body = applied
            ? [
                {
                  id: 101,
                  job_id: 11,
                  job_title: 'Campus Drive SWE',
                  company_name: 'Apex Tech',
                  package_lpa: 12.0,
                  location: 'Mumbai',
                  status: 'applied',
                  match_score: 88,
                  remarks: '',
                  interview_date: null,
                  applied_at: '2026-12-06T00:00:00Z',
                  drive: { id: 11, drive_date: '2027-01-15T10:00:00Z', mode: 'On-Campus' },
                },
              ]
            : [];
        } else if (url.includes('/jobs/recommended')) {
          body = [
            {
              id: 11,
              title: 'Campus Drive SWE',
              description: 'Campus placement role',
              required_skills: ['Python'],
              package_lpa: 12.0,
              location: 'Mumbai',
              job_type: 'Full-Time',
              min_cgpa: 7.0,
              max_backlogs: 0,
              allowed_branches: ['MCA'],
              deadline: '2027-01-20T00:00:00Z',
              company: { id: 1, name: 'Apex Tech', industry: 'Software', website: 'https://apex.example' },
              drive: { id: 11, drive_date: '2027-01-15T10:00:00Z', mode: 'On-Campus', rounds: ['OA', 'Tech'] },
              applied_status: applied ? 'applied' : null,
              match_score: 88,
              matched_skills: ['Python'],
              missing_skills: [],
              why_matches: 'Meets all criteria',
              eligibility: { eligible: true, rules: [{ rule: 'Min CGPA 7.0', passed: true, actual: '8.5' }] },
            },
          ];
        }
        return new Response(JSON.stringify(body), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      })
    );

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <MemoryRouter>
        <QueryClientProvider client={client}>
          <ToastProvider>
            <StudentOverviewPage />
            <JobsPage />
            <ApplicationsPage />
          </ToastProvider>
        </QueryClientProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.queryByText(/Portfolio Items/i)).not.toBeInTheDocument();
      expect(screen.getByText('Jobs and Drives')).toBeInTheDocument();
      expect(screen.getByText('Applied · 1 Open')).toBeInTheDocument();
      expect(screen.getByText('No Applications Yet')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'One-Click Apply' }));

    await waitFor(() => {
      expect(screen.getByText('Status: APPLIED')).toBeInTheDocument();
      expect(screen.getByText('1 Applications')).toBeInTheDocument();
      expect(screen.getAllByText('Campus Drive SWE').length).toBeGreaterThanOrEqual(2);
      expect(screen.getAllByText('Drive: On-Campus').length).toBeGreaterThanOrEqual(2);
    });
  });

  it('renders multilingual Career AI Coach with Text/Voice modes and language switching', async () => {
    const scrollMock = vi.fn();
    Element.prototype.scrollIntoView = scrollMock;

    const chatCalls: Array<{ url: string; body?: string }> = [];
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        chatCalls.push({ url, body: typeof init?.body === 'string' ? init.body : undefined });
        if (url.includes('/chat/status')) {
          return new Response(
            JSON.stringify({
              configured: false,
              text_model: 'gemini-2.5-flash',
              live_model: 'gemini-3.1-flash-live-preview',
              voice_supported: false,
              supported_languages: [
                { code: 'auto', label: 'Auto Detect', native_label: 'Auto Detect' },
                { code: 'en', label: 'English', native_label: 'English' },
                { code: 'hi', label: 'Hindi', native_label: 'हिन्दी' },
                { code: 'mr', label: 'Marathi', native_label: 'मराठी' },
                { code: 'hinglish', label: 'Hinglish', native_label: 'Hinglish' },
              ],
              free_tier_notes: [],
            }),
            { status: 200, headers: { 'Content-Type': 'application/json' } }
          );
        }
        if (url.includes('/chat/history')) {
          return new Response(JSON.stringify([]), {
            status: 200,
            headers: { 'Content-Type': 'application/json' },
          });
        }
        if (url.includes('/chat/stream')) {
          return new Response('Namaste! Aapka profile strong hai.', {
            status: 200,
            headers: { 'Content-Type': 'text/plain' },
          });
        }
        return new Response(JSON.stringify({}), { status: 200 });
      })
    );

    render(<CareerChatbotWidget />);
    fireEvent.click(screen.getByRole('button', { name: 'Open PlaceIQ Career Chatbot' }));

    await waitFor(() => {
      expect(screen.getAllByText('PlaceIQ Career Coach').length).toBeGreaterThanOrEqual(1);
      expect(screen.getByText('Key Needed')).toBeInTheDocument();
      expect(screen.getByRole('tab', { name: /Text Chat/i })).toBeInTheDocument();
      expect(screen.getByRole('tab', { name: /Voice Live/i })).toBeInTheDocument();
    });

    const langSelect = screen.getByLabelText('Coach language') as HTMLSelectElement;
    expect(langSelect.value).toBe('auto');
    fireEvent.change(langSelect, { target: { value: 'hinglish' } });
    expect(langSelect.value).toBe('hinglish');

    const input = screen.getByPlaceholderText('Ask in English, Hindi, Marathi, Hinglish...');
    fireEvent.change(input, { target: { value: 'Mera resume kaise improve karu?' } });
    fireEvent.click(screen.getByRole('button', { name: 'Send chat message' }));

    await waitFor(() => {
      expect(screen.getByText('Namaste! Aapka profile strong hai.')).toBeInTheDocument();
    });
    const streamCall = chatCalls.find((c) => c.url.includes('/chat/stream'));
    expect(streamCall?.body).toContain('"language":"hinglish"');

    fireEvent.click(screen.getByRole('tab', { name: /Voice Live/i }));
    await waitFor(() => {
      expect(screen.getByLabelText('Live audio waveform')).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Start Voice Conversation/i })).toBeInTheDocument();
    });
  });

  it('handles Mock Interview voice recognition, pauses, deduplication, fallback, errors, and submission flow', async () => {
    // 1. Speech utility unit assertions (short/long/pauses/duplicates/errors)
    expect(mergeTranscriptSegment('Built FastAPI services', 'services with PostgreSQL and caching.')).toBe(
      'Built FastAPI services with PostgreSQL and caching.'
    );
    expect(mergeTranscriptSegment('Mera project React pe hai', 'Mera project React pe hai aur fast hai.')).toBe(
      'Mera project React pe hai aur fast hai.'
    );
    const segs = extractRecognitionSegments([
      { isFinal: true, length: 1, 0: { transcript: 'First sentence complete.' } },
      { isFinal: false, length: 1, 0: { transcript: 'still speaking now' } },
    ]);
    expect(segs.finalText).toBe('First sentence complete.');
    expect(segs.interimText).toBe('still speaking now');
    expect(mapMicrophoneError({ name: 'NotAllowedError' })).toContain('Microphone permission denied');
    expect(mapSpeechError('no-speech').ignore).toBe(true);
    expect(mapSpeechError('network').useAudioFallback).toBe(true);

    // 2. Mock Web Speech + MediaDevices + API for component workflow
    const fakeTrack = { stop: vi.fn(), onended: null as null | (() => void) };
    const fakeStream = { getTracks: () => [fakeTrack], getAudioTracks: () => [fakeTrack] };
    const getUserMediaMock = vi
      .fn()
      .mockRejectedValueOnce({ name: 'NotAllowedError' })
      .mockResolvedValue(fakeStream);

    Object.defineProperty(navigator, 'mediaDevices', {
      configurable: true,
      value: { getUserMedia: getUserMediaMock },
    });

    const createdRecognitions: Array<{
      continuous: boolean;
      interimResults: boolean;
      lang: string;
      onresult: ((ev: unknown) => void) | null;
      onerror: ((ev: unknown) => void) | null;
      onend: (() => void) | null;
      start: ReturnType<typeof vi.fn>;
      stop: ReturnType<typeof vi.fn>;
      abort: ReturnType<typeof vi.fn>;
    }> = [];

    class FakeSpeechRecognition {
      continuous = false;
      interimResults = false;
      maxAlternatives = 1;
      lang = 'en-US';
      onresult: ((ev: unknown) => void) | null = null;
      onerror: ((ev: unknown) => void) | null = null;
      onend: (() => void) | null = null;
      start = vi.fn();
      stop = vi.fn();
      abort = vi.fn();
      constructor() {
        createdRecognitions.push(this);
      }
    }

    vi.stubGlobal('SpeechRecognition', FakeSpeechRecognition);

    const submittedAnswers: Array<{ question_index: number; answer: string; language: string }> = [];
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url.includes('/interviews/history')) {
          return new Response(JSON.stringify([]), { status: 200, headers: { 'Content-Type': 'application/json' } });
        }
        if (url.includes('/interviews/start')) {
          return new Response(
            JSON.stringify({
              id: 77,
              role: 'Software Development Engineer',
              difficulty: 'Medium',
              score: 0,
              feedback: { status: 'in_progress', language: 'hi', category_scores: [] },
              transcript: [
                { index: 0, category: 'Technical', question: 'Explain database indexing.', answer: null, evaluation: null },
                { index: 1, category: 'HR', question: 'Tell me about yourself.', answer: null, evaluation: null },
              ],
            }),
            { status: 201, headers: { 'Content-Type': 'application/json' } }
          );
        }
        if (url.includes('/interviews/77/answer')) {
          const body = JSON.parse(String(init?.body || '{}'));
          submittedAnswers.push(body);
          return new Response(
            JSON.stringify({
              id: 77,
              role: 'Software Development Engineer',
              difficulty: 'Medium',
              score: 8.5,
              feedback: { status: 'in_progress', language: body.language, category_scores: [{ category: 'Technical', score: 8.5 }] },
              transcript: [
                {
                  index: 0,
                  category: 'Technical',
                  question: 'Explain database indexing.',
                  answer: body.answer,
                  evaluation: {
                    score: 8.5,
                    strengths: ['Clear B-tree trade-offs.'],
                    improvements: ['Mention write amplification.'],
                    sample_answer: 'Indexes speed up reads using B-trees while slightly slowing writes.',
                    follow_up_question: 'When would you choose a composite index?',
                    engine: 'gemini:gemini-3.5-flash',
                  },
                },
                { index: 1, category: 'HR', question: 'Tell me about yourself.', answer: null, evaluation: null },
              ],
            }),
            { status: 200, headers: { 'Content-Type': 'application/json' } }
          );
        }
        return new Response(JSON.stringify({}), { status: 200 });
      })
    );

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <MemoryRouter>
        <QueryClientProvider client={client}>
          <ToastProvider>
            <MockInterviewPage />
          </ToastProvider>
        </QueryClientProvider>
      </MemoryRouter>
    );

    fireEvent.click(screen.getByRole('button', { name: 'Start' }));

    await waitFor(() => {
      expect(screen.getByText('Explain database indexing.')).toBeInTheDocument();
    });

    // 3. First mic click triggers permission denied cleanly + Retry button appears
    fireEvent.click(screen.getByRole('button', { name: 'Start Recording' }));
    await waitFor(() => {
      expect(screen.getAllByText(/Microphone permission denied/i).length).toBeGreaterThanOrEqual(1);
      expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument();
    });

    // 4. Retry succeeds -> starts continuous interim speech recognition
    fireEvent.click(screen.getByRole('button', { name: 'Retry' }));
    await waitFor(() => {
      expect(createdRecognitions.length).toBeGreaterThanOrEqual(1);
      expect(screen.getByRole('button', { name: 'Stop Recording' })).toBeInTheDocument();
    });

    const rec1 = createdRecognitions[0];
    expect(rec1.continuous).toBe(true);
    expect(rec1.interimResults).toBe(true);

    // Emit interim + final spoken words
    rec1.onresult?.({
      results: [
        { isFinal: true, length: 1, 0: { transcript: 'B-tree index speeds up lookups.' } },
        { isFinal: false, length: 1, 0: { transcript: 'writes become slightly slower' } },
      ],
    });

    await waitFor(() => {
      expect(screen.getByText(/Hearing \(Interim\):/i)).toBeInTheDocument();
      expect(screen.getByDisplayValue('B-tree index speeds up lookups.')).toBeInTheDocument();
    });

    // Simulate pause -> rec1.onend fires -> must preserve prior final text & stay recording
    rec1.onend?.();
    await waitFor(() => {
      expect(createdRecognitions.length).toBeGreaterThanOrEqual(2);
    }, { timeout: 1000 });

    const rec2 = createdRecognitions[1];
    rec2.onresult?.({
      results: [{ isFinal: true, length: 1, 0: { transcript: 'It adds minor write overhead.' } }],
    });

    // Stop recording & allow manual editing before submit
    fireEvent.click(screen.getByRole('button', { name: 'Stop Recording' }));

    const textarea = screen.getByLabelText(/Your Response/i) as HTMLTextAreaElement;
    await waitFor(() => {
      expect(textarea.value).toContain('B-tree index speeds up lookups.');
      expect(textarea.value).toContain('It adds minor write overhead.');
    });

    // Switch to typing to refine answer, then submit
    fireEvent.change(textarea, { target: { value: `${textarea.value} Tested with SQL.` } });
    fireEvent.click(screen.getByRole('button', { name: /Submit & Evaluate Answer/i }));

    await waitFor(() => {
      expect(submittedAnswers.length).toBe(1);
      expect(submittedAnswers[0].question_index).toBe(0);
      expect(screen.getByText('Tell me about yourself.')).toBeInTheDocument();
      expect(screen.getByText(/When would you choose a composite index\?/i)).toBeInTheDocument();
    });
  });

  it('renders centered thick-white-bordered HTML5 alumni video frame without TIMSCDR wrapper or YouTube embeds', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        let body: unknown = {};
        if (url.includes('/students/me')) {
          body = {
            user_id: 188,
            name: 'Amit Rai',
            display_name: 'Amit Rai',
            email: 'amit@gmail.com',
            roll_no: '1001',
            program: 'MCA',
            year: 'FY',
            batch_division: 'A',
            academic_year: '2026-27',
            semester: 1,
            profile_claimed: true,
            branch: 'MCA',
            passout_year: 2028,
            cgpa: 0,
            backlogs: 0,
            tenth_pct: 0,
            twelfth_pct: 0,
            phone: '',
            github_url: '',
            linkedin_url: '',
            target_role: 'Software Development Engineer',
            about: '',
            completeness: { percentage: 25, missing: ['CGPA'], ml_unlocked: false, ml_missing: ['CGPA (> 0)'] },
            skills: [],
            projects: [],
            internships: [],
            certifications: [],
          };
        } else if (url.includes('/predictions/me')) {
          body = { locked: true, probability: null, risk_level: 'High', predicted_package_band: 'TBD' };
        } else if (url.includes('/applications/me')) {
          body = [];
        } else if (url.includes('/jobs/recommended')) {
          body = [];
        } else if (url.includes('alumni-videos')) {
          body = {
            items: [
              {
                id: 1,
                alumni_name: 'TIMSCDR MCA Alumni Showcase',
                batch_label: 'MCA Program',
                current_company: 'TIMSCDR Mumbai',
                current_designation: 'Official Alumni Showcase',
                video_type: 'mp4',
                video_url: 'https://www.timscdrmumbai.in/images/Carasouel/TIMSCDR-head-web-1.mp4',
                poster_url: '',
                display_order: 1,
                is_featured: true,
                is_active: true,
                source_url: 'https://www.timscdrmumbai.in/',
                source_title: 'TIMSCDR Official Homepage',
              },
              {
                id: 2,
                alumni_name: 'Ms. Uploaded Testimonial',
                batch_label: 'MCA Batch 2020-2022',
                current_company: 'TCS',
                current_designation: 'Systems Engineer',
                video_type: 'uploaded',
                video_url: '/api/v1/timscdr/alumni-videos/media/sample_alumni.mp4',
                poster_url: '',
                display_order: 2,
                is_featured: false,
                is_active: true,
                source_url: 'https://www.timscdrmumbai.in/',
                source_title: 'Admin Uploaded Video',
              },
            ],
          };
        }
        return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } });
      })
    );

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <MemoryRouter>
        <QueryClientProvider client={client}>
          <ToastProvider>
            <StudentOverviewPage />
            <AdminAlumniVideosPanel />
          </ToastProvider>
        </QueryClientProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      // Student sidebar Home navigation label replaces Overview
      expect(STUDENT_NAV[0].label).toBe('Home');
      expect(STUDENT_NAV.some((item) => item.label === 'Overview')).toBe(false);

      // Old locked/announcement panels remain removed
      expect(screen.queryByText('Placement Prediction Locked')).not.toBeInTheDocument();
      expect(screen.queryByText('Campus Placement Announcements')).not.toBeInTheDocument();

      // External TIMSCDR webpage badge / outer building wrapper / iframes must NOT render
      expect(screen.queryByText('TIMSCDR Official Showcase')).not.toBeInTheDocument();
      expect(document.querySelector('iframe')).toBeNull();

      // Native Placel heading + HTML5 video frame render cleanly without controls or YouTube
      expect(screen.getByText('Meet Our Alumni')).toBeInTheDocument();
      const videoEl = screen.getByLabelText('TIMSCDR MCA Alumni Showcase alumni video') as HTMLVideoElement;
      expect(videoEl).toBeInTheDocument();
      expect(videoEl.hasAttribute('controls')).toBe(false);
      expect(videoEl.hasAttribute('loop')).toBe(true);
      expect(videoEl.hasAttribute('playsinline')).toBe(true);
      expect(videoEl).toHaveAttribute('preload', 'metadata');
      expect(videoEl.muted).toBe(true);
      expect(videoEl.className).toContain('bg-black');
      expect(videoEl.className).toContain('object-contain');

      // Admin video manager supports upload & direct MP4 URL without YouTube/Vimeo mentions
      expect(screen.getByText('Add Meet Our Alumni Video')).toBeInTheDocument();
      expect(screen.getByRole('button', { name: 'Upload Video File' })).toBeInTheDocument();
      expect(screen.getByRole('button', { name: 'Direct MP4 / Video URL' })).toBeInTheDocument();
      expect(screen.queryByText(/YouTube/i)).not.toBeInTheDocument();
      expect(screen.getByRole('button', { name: 'Move Ms. Uploaded Testimonial up' })).toBeInTheDocument();
    });

    // Video error skips cleanly to next playable HTML5 video rather than failing hard
    const firstVideo = screen.getByLabelText('TIMSCDR MCA Alumni Showcase alumni video');
    fireEvent.error(firstVideo);
    await waitFor(() => {
      expect(screen.getByLabelText('Ms. Uploaded Testimonial alumni video')).toBeInTheDocument();
    });
  });
});
