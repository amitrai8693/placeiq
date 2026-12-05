export interface SkillItem {
  id: number;
  name: string;
  category: string;
}

export interface StudentSkillItem {
  id: number;
  skill_id: number;
  skill_name: string;
  category: string;
  level: number;
}

export interface ProjectItem {
  id: number;
  student_id: number;
  title: string;
  description: string;
  tech_stack: string;
  link: string;
}

export interface InternshipItem {
  id: number;
  student_id: number;
  company: string;
  role: string;
  duration_months: number;
  description: string;
}

export interface CertificationItem {
  id: number;
  student_id: number;
  title: string;
  issuer: string;
  year: number;
  link: string;
}

export interface StudentProfile {
  user_id: number;
  name: string;
  display_name: string;
  email: string | null;
  roll_no: string;
  program: string;
  year: string;
  batch_division: 'A' | 'B' | 'C' | 'D' | 'E' | string;
  academic_year: string;
  semester: number;
  profile_claimed: boolean;
  branch: string;
  passout_year: number;
  cgpa: number;
  backlogs: number;
  tenth_pct: number;
  twelfth_pct: number;
  phone: string;
  github_url: string;
  linkedin_url: string;
  target_role: string;
  about: string;
  completeness: {
    percentage: number;
    missing: string[];
    ml_unlocked: boolean;
    ml_missing: string[];
  };
  skills: StudentSkillItem[];
  projects: ProjectItem[];
  internships: InternshipItem[];
  certifications: CertificationItem[];
}
