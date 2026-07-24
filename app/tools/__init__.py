"""Function tools available to the AI agent."""

from .base import FunctionTool
from .course_tools import GetCourseDetailsTool, SearchCoursesTool
from .enrollment_tools import CreatePlannedEnrollmentTool
from .student_tools import (
    AnalyzeAcademicRiskTool,
    BuildSemesterPlanTool,
    GetAcademicSummaryTool,
    GetAvailableCoursesTool,
    GetCourseRecommendationsTool,
    GetStudentProfileTool,
)

__all__ = [
    "FunctionTool",
    "GetStudentProfileTool",
    "GetAcademicSummaryTool",
    "GetAvailableCoursesTool",
    "GetCourseRecommendationsTool",
    "BuildSemesterPlanTool",
    "AnalyzeAcademicRiskTool",
    "GetCourseDetailsTool",
    "SearchCoursesTool",
    "CreatePlannedEnrollmentTool",
    "get_default_tools",
]


def get_default_tools() -> list[FunctionTool]:
    """Return one instance of every function tool available to the agent."""
    return [
        GetStudentProfileTool(),
        GetAcademicSummaryTool(),
        GetAvailableCoursesTool(),
        GetCourseRecommendationsTool(),
        BuildSemesterPlanTool(),
        AnalyzeAcademicRiskTool(),
        GetCourseDetailsTool(),
        SearchCoursesTool(),
        CreatePlannedEnrollmentTool(),
    ]
