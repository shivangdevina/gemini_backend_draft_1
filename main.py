from fastapi import FastAPI, HTTPException, status
from supabase import create_client, Client
from pydantic import BaseModel
from typing import Optional
from llm_research_todo_generated import generate_research_todo
import os
from typing import List, Dict
from typing_extensions import TypedDict
from uuid import UUID
from notebooks.research_work import final_call
from notebooks.prd_to_todo import final_call_todo


# --- Supabase Setup ---
SUPABASE_URL="https://irxarcgmiogdplpqjfix.supabase.co"
SUPABASE_KEY="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImlyeGFyY2dtaW9nZHBscHFqZml4Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzAwMzYyNTksImV4cCI6MjA4NTYxMjI1OX0.YS1gNHW4BOX5ffvzaK-sRRLFjsmew8HVj1RCIuOfdkA"
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

app = FastAPI()


class MockProject(BaseModel):
    project_name: str
    team_leader: str  # This must be a UUID string
    problem_statement: Optional[str] = "No statement provided"
    hackathon_name: Optional[str] = "Generic Hackathon"

@app.post("/add-mock-project")
async def add_mock_data(project: MockProject):
    try:
        # Prepare the data for insertion
        # Note: id, team_id, and created_at are handled by Supabase defaults
        data_to_insert = {
            "project_name": project.project_name,
            "team_leader": project.team_leader,
            "problem_statement": project.problem_statement,
            "hackathon_name": project.hackathon_name
        }

        response = supabase.table("project_db").insert(data_to_insert).execute()

        return {
            "status": "success",
            "data_inserted": response.data
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class Person(TypedDict):
    name: str  # This will hold the string representation of the user_id UUID
    role: Dict[str, float]
    skills: List[str]

class TeamResponse(BaseModel):
    problem_statement: str
    team: List[Person]
    raw_topics: List[str]
    refined_topics: List[str]
    assignments: List[Dict[str, str]]

class PRDText(BaseModel):
    prd_text: str

# API ENDPOINT FOR RESEARCH TO-DO GENERATION 
@app.get("/teams/{team_id}/members", response_model=List[Dict[str, str]])
async def get_team_members(team_id: UUID):
    try:
        # 1. Fetch team record to get the UUID array
        team_response = supabase.table("team_db") \
            .select("team_members") \
            .eq("team_id", str(team_id)) \
            .maybe_single() \
            .execute()

        if not team_response.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Team not found"
            )
        


        member_ids: List[str] = team_response.data.get("team_members", [])

        if not member_ids:
            return []

        # 2. Fetch profiles using user_id instead of full_name
        user_response = supabase.table("user_profiles") \
            .select("user_id, role, skills") \
            .in_("user_id", member_ids) \
            .execute()

        profiles = user_response.data

        
        ps = supabase.table("project_db") \
            .select("problem_statement") \
            .eq("team_id", str(team_id)) \
            .order("created_at", desc=True) \
            .limit(1) \
            .execute()

        if not ps.data:
            raise HTTPException(
                status_code=404, 
                detail=f"No project found for team_id: {team_id}"
            )

        # 3. Build response: Convert user_id UUID to string and map to 'name'
        result: List[Person] = [
            {
                "name": str(profile.get("user_id")),
                "role": profile.get("role", {}),
                "skills": profile.get("skills", [])
            }
            for profile in profiles
        ]
        
        answer = final_call(result,ps.data[0].get("problem_statement"))
        return answer["assignments"]

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error during data retrieval"
        )


# API ENDPOINT FOR IMPLEMENTATION TO-DO GENERATION
@app.get("/teams/{project_id}")
async def get_team_members(project_id: UUID):
    try:
        # 1. Fetch team record to get the UUID array
        team_response = supabase.table("team_db") \
            .select("team_members") \
            .eq("project_id", str(project_id)) \
            .maybe_single() \
            .execute()

        print(f"DEBUG: team_response={team_response}")
        if team_response is None or not team_response.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Team not found"
            )
        


        member_ids: List[str] = team_response.data.get("team_members", [])

        if not member_ids:
            return []

        # 2. Fetch profiles using user_id instead of full_name
        user_response = supabase.table("user_profiles") \
            .select("user_id, role, skills") \
            .in_("user_id", member_ids) \
            .execute()
        
        print(f"DEBUG: user_response={user_response}")
        if user_response is None:
             raise HTTPException(status_code=500, detail="User response is None")

        profiles = user_response.data

        
        ps = supabase.table("ideation_stage") \
            .select("prd") \
            .eq("project_id", str(project_id)) \
            .limit(1) \
            .execute()
        
        print(f"DEBUG: ps={ps}")
        if ps is None:
             raise HTTPException(status_code=500, detail="PRD response is None")

        if not ps.data:
            raise HTTPException(
                status_code=404, 
                detail=f"No PRD found for project_id: {project_id}"
            )

        # 3. Build response: Convert user_id UUID to string and map to 'name'
        result: List[Person] = [
            {
                "name": str(profile.get("user_id")),
                "role": profile.get("role", {}),
                "skills": profile.get("skills", [])
            }
            for profile in profiles
        ]
        
        answer = final_call_todo(ps.data[0].get("prd"), result)
        return answer["tasks"]

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error: {str(e)}"
        )

#RENDERING TEAM MEMBER DETAILS ON THE MANAGE TEAM PAGE
@app.get(
    "/manage-team/{project_id}",
)
async def get_project_team_details(project_id: UUID):
    """
    Retrieves the complete team roster for a given project ID.
    Performs a relational lookup from Project -> Team -> User Profiles.
    """
    try:
        # 1. Retrieve team_id from project_db
        project_query = supabase.table("project_db") \
            .select("team_id") \
            .eq("id", str(project_id)) \
            .maybe_single() \
            .execute()

        if not project_query.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found"
            )

        team_id = project_query.data.get("team_id")

        # 2. Retrieve team_members (UUID array) from team_db
        team_query = supabase.table("team_db") \
            .select("team_members") \
            .eq("team_id", team_id) \
            .maybe_single() \
            .execute()

        if not team_query.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Associated team records not found"
            )

        member_ids = team_query.data.get("team_members", [])

        # Handle empty team scenario
        if not member_ids:
            return []

        # 3 & 4. Bulk Query user_profiles (Optimized from N+1 to 1 query)
        # We fetch all users where id is in the member_ids list
        user_query = supabase.table("user_profiles") \
            .select("user_id, full_name, role") \
            .in_("user_id", member_ids) \
            .execute()

        # 5. Collect and Format Results
        roster = []
        for user in user_query.data:
            role_data = user.get("role", {})
            
            # If role_data is a dict like {"student": 1}, extract the keys
            if isinstance(role_data, dict):
                # Joins keys if multiple exist (e.g., "student, developer") 
                # or just use next(iter(role_data)) if you only ever want one.
                role_value = ", ".join(role_data.keys()) 
            else:
                role_value = str(role_data)

            roster.append({
                "user_id": user["user_id"],
                "name": user["full_name"],
                "role": role_value
            })

        return roster

    except APIError as e:
        # Log the error here for internal observability
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database connectivity error: {e.message}"
        )
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected internal error occurred."
        )


@app.get("/")
async def root():
    return {"message": "API is active. Use /research-todo/{project_id} to generate tasks."}




# {
#     "status": "success",
#     "data_inserted": [
#         {
#             "id": "d3f0a629-b515-4553-a585-f234fe97914d",
#             "project_name": "AI Research Assistant",
#             "team_id": "0bac0234-f68d-4777-9956-7c47d77a6a10",
#             "team_leader": "550e8400-e29b-41d4-a716-446655440000",
#             "hackathon_link": null,
#             "hackathon_name": "Gemini Hackathon 2026",
#             "current_state": "Manage Team",
#             "created_at": "2026-02-05T22:16:23.395771+00:00",
#             "problem_statement": "Students struggle to organize research papers."
#         }
#     ]
# }