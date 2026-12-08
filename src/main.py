from src import process_data as pd
from src import database as db
from src import interact_db as iDB
from fastapi import FastAPI, Depends, HTTPException
from src import schemas as res
from sqlalchemy.orm import Session
import sqlalchemy as sa

app = FastAPI()

# Not needed endpoint, can be used for testing if the API is running at all
@app.get("/")
def read_root():
    return {"message": "Welcome to the GitHub Analyzer API!", "status": "API is running successfully."}

@app.get("/api/users", response_model=list[res.UserResponse])
def get_users(session: Session = Depends(db.get_db)):
    """
    Get all users from the database
    """
    users = session.scalars(sa.select(db.User)).all()
    return users

# Not getting used at the moment
# Also current implementation of this endpoint uses username, which is not unique, 
# and uses an additional function call to fetch the user ID from GitHub API, which is not ideal and makes testing more difficult.
@app.get("/api/users/{username}", response_model=res.UserResponse)
def get_user(username: str, session: Session = Depends(db.get_db)):
    """
    Get a specific user and their statistics + repositories from the database by username
    """
    
    # Fetch user ID from GitHub API to ensure the user exists 
    # and gets the right user from the database, as the username is not unique in the database 
    # but the user ID is.
    user_id = pd.fetch_user_id(username)

    # If the user ID is None, it means the user does not exist on GitHub, so we raise a 404 error.
    if user_id is None:
        raise HTTPException(status_code=404, detail=f"User '{username}' not found on GitHub.")

    user = session.scalar(sa.select(db.User).where(db.User.id == user_id))

    # If the user is not found in the database, raise a 404 error.
    if user is None:
        raise HTTPException(status_code=404, detail=f"User '{username}' not found in the database.")

    return user

@app.get("/api/repos", response_model=list[res.RepoResponse])
def get_repos(session: Session = Depends(db.get_db)):
    """
    Get all repositories from the database
    """
    repos = session.scalars(sa.select(db.Repo)).all()
    return repos

# Not getting used at the moment
@app.get("/api/repos/{repo_id}", response_model=res.RepoResponse)
def get_repo(repo_id: int, session: Session = Depends(db.get_db)):
    """
    Get a specific repository from the database by its ID
    ID is unique for each repository, but name can be the same for different repositories
    if it is owned by different users, so we use the ID to get the right repository.
    """
    repo = session.scalar(sa.select(db.Repo).where(db.Repo.id == repo_id))

    # If the repository is not found in the database, raise a 404 error.
    if repo is None:
        raise HTTPException(status_code=404, detail=f"Repository with ID '{repo_id}' not found in the database.")

    return repo

# Same thing as the get_user endpoint, might need to be changed to use user id or
# the fetch_user_id function needs to be removed/replaced with a different function
# But using username is more user friendly and easier to use for the user, so we will keep it for now.
@app.post("/api/analyze/{username}", response_model=res.UserResponse)
def save_user(username: str, session: Session = Depends(db.get_db)):
    """
    Save a new user, their stats and repositories by fetching data from the GitHub API and saving it to the database
    """
    # Fetch user ID and repositories from GitHub API
    user_id = pd.fetch_user_id(username)
    if user_id is None:
        raise HTTPException(status_code=404, detail=f"User '{username}' not found on GitHub.")
    
    raw_data = pd.fetch_user_repos(username)
    user_repos = pd.analyze_repos(raw_data)

    stats = pd.calculate_stats(user_repos, user_id, username)

    # Save the user, their statistics and repositories to the database
    iDB.save_user_profile(session, stats, user_repos)

    # Retrieve the saved user from the database to return as a response
    db_user = session.scalar(sa.select(db.User).where(db.User.id == user_id))
    
    if db_user is None:
        raise HTTPException(status_code=404, detail=f"User with ID '{user_id}' not found in the database.")

    return db_user
