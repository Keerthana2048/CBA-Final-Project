
def generate_match_report(sport, team1, team2, match_data=""):
    report = f"""
========== SPORTSPHERE AI MATCH REPORT ==========

Sport: {sport}

Team 1: {team1}
Team 2: {team2}

1. MATCH PREVIEW
{team1} will face {team2} in an exciting {sport} match.

2. TEAM COMPARISON
Team 1: {team1}
Team 2: {team2}

3. TEAM STRENGTHS
{team1}: Team performance and match strategy.
{team2}: Team performance and match strategy.

4. POSSIBLE OUTCOME
The result depends on team performance during the match.

5. FINAL ANALYSIS
Both teams have a chance to win.
More match statistics are needed for a reliable prediction.

Match Information:
{match_data if match_data else "No match statistics provided."}

================================================
"""
    return report.strip()


if __name__ == "__main__":
    print("SportSphere AI Match Analyst")

    print(generate_match_report(
        sport="Cricket",
        team1="India",
        team2="Australia",
        match_data="No live match statistics provided."
    ))
