import { apiRequest } from './api'
import type {
  AcademicSummary,
  AvailableCourse,
  CourseRecommendationsResponse,
  PlannedEnrollmentsResponse,
  RiskAnalysisResponse,
  SemesterPlanResponse,
  StudentProfile,
} from '../types/student'
import type { DifficultyLevel } from '../types/course'

export function getProfile(studentId: number, token: string) {
  return apiRequest<StudentProfile>(`/students/${studentId}/profile`, { token })
}

export function updateOwnProfile(
  token: string,
  profile: {
    department: string
    yearLevel: number
    maxWeeklyCredits: number
  },
) {
  return apiRequest<{ message: string; profile: StudentProfile }>('/students/me/profile', {
    method: 'PATCH',
    token,
    body: {
      department: profile.department,
      year_level: profile.yearLevel,
      max_weekly_credits: profile.maxWeeklyCredits,
    },
  })
}

export function getOwnPlannedEnrollments(token: string) {
  return apiRequest<PlannedEnrollmentsResponse>('/students/me/planned-enrollments', {
    token,
  })
}

export function createOwnPlannedEnrollment(
  token: string,
  courseId: number,
  semester: string,
) {
  return apiRequest<{ message: string; enrollment: PlannedEnrollmentsResponse['enrollments'][number] }>(
    '/students/me/planned-enrollments',
    {
      method: 'POST',
      token,
      body: { course_id: courseId, semester },
    },
  )
}

export function deleteOwnPlannedEnrollment(token: string, enrollmentId: number) {
  return apiRequest<{ message: string }>(
    `/students/me/planned-enrollments/${enrollmentId}`,
    { method: 'DELETE', token },
  )
}

export function getAcademicSummary(studentId: number, token: string) {
  return apiRequest<AcademicSummary>(`/students/${studentId}/academic-summary`, {
    token,
  })
}

export function getAvailableCourses(studentId: number, token: string) {
  return apiRequest<AvailableCourse[]>(
    `/students/${studentId}/available-courses`,
    { token },
  )
}

export function getCourseRecommendations(
  studentId: number,
  token: string,
  options: { preferredDifficulty?: DifficultyLevel; maxRecommendations?: number } = {},
) {
  return apiRequest<CourseRecommendationsResponse>(
    `/students/${studentId}/course-recommendations`,
    {
      method: 'POST',
      token,
      body: {
        preferred_difficulty: options.preferredDifficulty,
        max_recommendations: options.maxRecommendations,
      },
    },
  )
}

export function buildSemesterPlan(
  studentId: number,
  token: string,
  options: { maxCredits?: number; preferredDifficulty?: DifficultyLevel } = {},
) {
  return apiRequest<SemesterPlanResponse>(
    `/students/${studentId}/semester-plan`,
    {
      method: 'POST',
      token,
      body: {
        max_credits: options.maxCredits,
        preferred_difficulty: options.preferredDifficulty,
      },
    },
  )
}

export function analyzeRisk(studentId: number, token: string, courseIds: number[]) {
  return apiRequest<RiskAnalysisResponse>(
    `/students/${studentId}/risk-analysis`,
    {
      method: 'POST',
      token,
      body: { course_ids: courseIds },
    },
  )
}
