
import os
import google.generativeai as genai
import json
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure the Gemini API
API_KEY = "AIzaSyDlDjrg8Bt14sW1UNsjmlVwuDFVegWvt2M"
if not API_KEY:
    raise ValueError("GEMINI_API_KEY environment variable not set. Please set it in your .env file or environment.")

genai.configure(api_key=API_KEY)

def generate_research_todo(problem_statement: str):
    """
    Generates a research to-do list for a given problem statement using Gemini.
    Returns the response as a JSON object.
    """
    
    # Use a model that supports JSON mode. Gemini 1.5 Flash is a good choice for speed and efficiency.
    model = genai.GenerativeModel('gemini-3-flash-preview', generation_config={"response_mime_type": "application/json"})

    prompt = f"""
    You are an expert research assistant. 
    I have a problem statement that I need to research. 
    Please generate a comprehensive to-do list of research tasks to address this problem.
    
    Problem Statement: "{problem_statement}"

    Return the response strictly in the following JSON format:
    {{
        "problem_statement": "{problem_statement}",
        "tasks": [
            {{
                "id": 1,
                "task": "Task description",
                "status": "pending",
                "priority": "High/Medium/Low"
            }}
        ]
    }}
    """

    try:
        response = model.generate_content(prompt)
        # The response.text should be a JSON string
        return json.loads(response.text)
    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__":
    # Example usage
    statement = input("Enter your problem statement: ")
    if not statement:
        statement = "How to optimize battery life in electric vehicles using AI."
        print(f"No input provided. Using default: {statement}")
    
    result = generate_research_todo(statement)
    print(json.dumps(result, indent=4))
