from typing import List, Optional
from pydantic import BaseModel, Field


class SkillOut(BaseModel):
    id: int
    name: str
    category: str

    model_config = {"from_attributes": True}


class StudentSkillIn(BaseModel):
    skill_id: int
    level: int = Field(..., ge=1, le=5)


class StudentSkillOut(BaseModel):
    id: int
    skill_id: int
    skill_name: str
    category: str
    level: int


class ProjectIn(BaseModel):
    title: str = Field(..., min_length=2, max_length=180)
    description: str = ""
    tech_stack: str = ""
    link: str = ""


class ProjectOut(ProjectIn):
    id: int
    student_id: int

    model_config = {"from_attributes": True}


class InternshipIn(BaseModel):
    company: str = Field(..., min_length=2, max_length=160)
    role: str = Field(..., min_length=2, max_length=160)
    duration_months: int = Field(..., ge=1, le=36)
    description: str = ""


class InternshipOut(InternshipIn):
    id: int
    student_id: int

    model_config = {"from_attributes": True}


class CertificationIn(BaseModel):
    title: str = Field(..., min_length=2, max_length=180)
    issuer: str = Field(..., min_length=2, max_length=140)
    year: int = Field(..., ge=2000, le=2035)
    link: str = ""


class CertificationOut(CertificationIn):
    id: int
    student_id: int

    model_config = {"from_attributes": True}


class StudentProfileUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    display_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    branch: Optional[str] = Field(default=None, max_length=32)
    passout_year: Optional[int] = Field(default=None, ge=2020, le=2035)
    cgpa: Optional[float] = Field(default=None, ge=0.0, le=10.0)
    backlogs: Optional[int] = Field(default=None, ge=0, le=20)
    tenth_pct: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    twelfth_pct: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    phone: Optional[str] = Field(default=None, max_length=32)
    github_url: Optional[str] = Field(default=None, max_length=255)
    linkedin_url: Optional[str] = Field(default=None, max_length=255)
    target_role: Optional[str] = Field(default=None, max_length=120)
    about: Optional[str] = None


class CompletenessOut(BaseModel):
    percentage: int
    missing: List[str]
    ml_unlocked: bool
    ml_missing: List[str]


class StudentProfileOut(BaseModel):
    user_id: int
    name: str
    display_name: str
    email: Optional[str] = None
    roll_no: str
    program: str
    year: str
    batch_division: str
    academic_year: str
    semester: int
    profile_claimed: bool
    branch: str
    passout_year: int
    cgpa: float
    backlogs: int
    tenth_pct: float
    twelfth_pct: float
    phone: str
    github_url: str
    linkedin_url: str
    target_role: str
    about: str
    completeness: CompletenessOut
    skills: List[StudentSkillOut]
    projects: List[ProjectOut]
    internships: List[InternshipOut]
    certifications: List[CertificationOut]
