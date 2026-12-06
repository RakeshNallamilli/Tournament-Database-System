"""
create_tournament_db.py

Builds a SQLite tournament database (.db file) from the 3NF design:
tblTeams, tblCompetitors, tblResults, tblPoints, tblEvents, tblActivities, tblEvent_Type

The user enters:
  * the database file name
  * a name for each of the 7 tables (press Enter to accept the default)
  * up to 4 team names

The script then generates:
  * 5 randomly named competitors per team
  * 20 randomly named individual competitors (teamID is NULL)
  * an entry type for every team and every individual (R8):
      Single = enters one event only, All = enters all five events of their type
    Team members take their entry type from tblTeams, so it is stored once per team
    and the entry_type field in tblCompetitors is left NULL for them.
  * activities, event types, points, dated events and random results
  * 5 team events and 5 individual events. Where appropriate an activity runs
    as both a team event and an individual event (the general knowledge quiz).

Results follow the entry types: an All entrant has a result in every event of
their type, a Single entrant has a result in exactly one.

Points:
  * Individual events: rankID 1 to 20, 1st = 20 points down to 20th = 1 point
  * Team events: rankID 21 to 24, 1st = 20, 2nd = 15, 3rd = 10, 4th = 5

Uses only the Python standard library (sqlite3, random, re, os).
"""

import os
import random
import re
import sqlite3

MAX_TEAMS = 4
MEMBERS_PER_TEAM = 5
NUM_INDIVIDUALS = 20

# Team placings 1st to 4th. Stored in tblPoints after the individual ranks,
# so team results use rankIDs 21 to 24.
TEAM_POINTS = [20, 15, 10, 5]
TEAM_RANK_OFFSET = NUM_INDIVIDUALS  # team 1st place = rankID 21

# Default table names taken from the ERD. Keys are the internal role of each table.
DEFAULT_TABLES = {
    "teams": "tblTeams",
    "competitors": "tblCompetitors",
    "results": "tblResults",
    "points": "tblPoints",
    "events": "tblEvents",
    "activities": "tblActivities",
    "event_type": "tblEvent_Type",
}

FORENAMES = [
    "Alex", "Amelia", "Ava", "Ben", "Charlie", "Chloe", "Daniel", "Ella", "Ethan", "Evie",
    "Freya", "George", "Grace", "Harry", "Isla", "Jack", "Jacob", "Jessica", "Leo", "Lily",
    "Lucy", "Mia", "Noah", "Oliver", "Olivia", "Oscar", "Poppy", "Rosie", "Ruby", "Sam",
    "Sophie", "Thomas", "Toby", "William", "Zara", "Aisha", "Arjun", "Hannah", "Kai", "Megan",
    "Aaron", "Abigail", "Adam", "Adele", "Aidan", "Alana", "Albert", "Alfie", "Alice", "Alisha",
    "Amber", "Amir", "Amy", "Andrew", "Anna", "Archie", "Ariana", "Arthur", "Asha", "Austin",
    "Bella", "Beth", "Bethany", "Blake", "Bradley", "Brooke", "Caleb", "Callum", "Cameron", "Caitlin",
    "Carmen", "Carys", "Cerys", "Chantelle", "Ciara", "Connor", "Courtney", "Cody", "Dafydd", "Darcy",
    "David", "Declan", "Demi", "Dexter", "Dylan", "Eddie", "Eden", "Edward", "Eleanor", "Elijah",
    "Eliza", "Elliot", "Emily", "Emma", "Erin", "Esme", "Ezra", "Faith", "Farah", "Felix",
    "Finley", "Finn", "Florence", "Frankie", "Gabriel", "Gemma", "Georgia", "Gethin", "Gracie", "Gwen",
    "Hamza", "Harley", "Harriet", "Harvey", "Hayden", "Heidi", "Henry", "Holly", "Hugo", "Ibrahim",
    "Imogen", "Iris", "Isaac", "Isabel", "Ivy", "Jade", "Jake", "Jamal", "Jamie", "Jasmine",
    "Jayden", "Jenna", "Joel", "Jordan", "Joseph", "Joshua", "Jude", "Julia", "Kacper", "Katie",
    "Keira", "Kian", "Kieran", "Laila", "Lara", "Laura", "Layla", "Leah", "Liam", "Logan",
    "Louie", "Louis", "Luca", "Lucas", "Luke", "Maisie", "Maria", "Martha", "Mason", "Matilda",
    "Matthew", "Max", "Maya", "Millie", "Mohammed", "Molly", "Nadia", "Nathan", "Niamh", "Nina",
    "Owain", "Paige", "Patrick", "Phoebe", "Priya", "Rachel", "Rafael", "Reece", "Rhys", "Riley",
    "Robyn", "Ronan", "Rory", "Rowan", "Ryan", "Saanvi", "Sara", "Scarlett", "Sebastian", "Seren",
    "Sienna", "Sofia", "Stanley", "Summer", "Tegan", "Teddy", "Theo", "Tia", "Tyler", "Valentina",
    "Victoria", "Violet", "Wiktoria", "Willow", "Xavier", "Yasmin", "Yusuf", "Zach", "Zain", "Zoe",
    "Rhiannon", "Osian", "Elin", "Ffion", "Cai", "Ioan", "Nia", "Lowri", "Bryn", "Carwyn",
    "Mabli", "Tomos", "Dewi", "Efa", "Kayla", "Lexi", "Lola", "Ayaan", "Darius", "Eshan",
    "Fatima", "Hana", "Ishaan", "Kofi", "Leila", "Malik", "Mei", "Omar", "Ravi", "Sana",
]

SURNAMES = [
    "Ahmed", "Baker", "Bennett", "Brown", "Clarke", "Cooper", "Davies", "Edwards", "Evans", "Green",
    "Hall", "Harris", "Hughes", "Jackson", "James", "Jones", "Khan", "Lewis", "Morgan", "Morris",
    "Patel", "Phillips", "Price", "Roberts", "Robinson", "Shaw", "Smith", "Taylor", "Thomas", "Turner",
    "Walker", "Ward", "Watson", "White", "Williams", "Wilson", "Wood", "Wright", "Young", "Owen",
    "Abbott", "Adams", "Allen", "Anderson", "Armstrong", "Atkinson", "Bailey", "Ball", "Barker", "Barnes",
    "Bates", "Bell", "Berry", "Bird", "Bishop", "Black", "Booth", "Bowen", "Bradley", "Brooks",
    "Burton", "Butler", "Campbell", "Carr", "Carter", "Chambers", "Chapman", "Chen", "Clark", "Coleman",
    "Collins", "Cook", "Cox", "Cross", "Dale", "Dawson", "Day", "Dean", "Dixon", "Doyle",
    "Duncan", "Dunn", "Elliott", "Ellis", "Farrell", "Fisher", "Fleming", "Fletcher", "Ford", "Foster",
    "Fox", "Francis", "Fraser", "Gardner", "Gibson", "Gill", "Gordon", "Graham", "Grant", "Gray",
    "Griffiths", "Hamilton", "Hardy", "Hart", "Hayes", "Henderson", "Hill", "Holmes", "Hopkins", "Howard",
    "Hudson", "Hunt", "Hussain", "Jenkins", "Johnson", "Johnston", "Kaur", "Kelly", "Kennedy", "King",
    "Knight", "Lane", "Lawrence", "Lee", "Lloyd", "Lowe", "Marshall", "Martin", "Mason", "Matthews",
    "Miller", "Mills", "Mitchell", "Moore", "Murphy", "Murray", "Nash", "Nelson", "Newman", "Nicholls",
    "Norris", "Oliver", "Owens", "Palmer", "Parker", "Parry", "Pearce", "Pearson", "Perry", "Porter",
    "Powell", "Pritchard", "Quinn", "Reed", "Rees", "Reid", "Reynolds", "Rhodes", "Richards", "Richardson",
    "Riley", "Rose", "Ross", "Russell", "Ryan", "Saunders", "Scott", "Sharma", "Simpson", "Singh",
    "Slater", "Spencer", "Stevens", "Stewart", "Stone", "Sutton", "Thompson", "Thomson", "Tucker", "Wade",
    "Wallace", "Walsh", "Warren", "Webb", "Wells", "West", "Wheeler", "Whitehead", "Wilkinson", "Willis",
    "Woods", "Yates", "Ali", "Begum", "Bhatt", "Chowdhury", "Das", "Fernandes", "Gupta", "Hassan",
    "Iqbal", "Joshi", "Kowalski", "Mahmood", "Malik", "Mensah", "Nowak", "Okafor", "Osei", "Rahman",
    "Rossi", "Silva", "Wong", "Zhang", "Nguyen", "Kim", "Lopez", "Garcia", "Martinez", "Rodriguez",
    "Novak", "Llewellyn", "Pugh", "Prosser", "Rowlands", "Vaughan", "Gwynne", "Bevan", "Howells", "Meredith",
    "Probert", "Watkins", "Jeffreys", "Bowden", "Cartwright", "Draper", "Fowler", "Gilbert", "Goodwin", "Hodgson",
]

ENTRY_TYPES = ("Single", "All")

# Activities: what is actually done. An activity can be used by more than one event.
ACTIVITIES = [
    "4 x 100 metre relay",       # 1
    "Tug of war",                # 2
    "Five a side football",      # 3
    "100 metre sprint",          # 4
    "Long jump",                 # 5
    "Chess",                     # 6
    "General knowledge quiz",    # 7
    "Archery",                   # 8
    "Swimming 50 metre relay",   # 9
]

# Events: (activity description, event type). Five team events and five
# individual events. The quiz runs as both a team and an individual event.
EVENTS = [
    ("4 x 100 metre relay", "Team"),
    ("Tug of war", "Team"),
    ("Five a side football", "Team"),
    ("Swimming 50 metre relay", "Team"),
    ("General knowledge quiz", "Team"),
    ("100 metre sprint", "Individual"),
    ("Long jump", "Individual"),
    ("Chess", "Individual"),
    ("General knowledge quiz", "Individual"),
    ("Archery", "Individual"),
]
EVENT_START_DAY = 12  # first event on 12 June 2026, then one event per day

IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")


# ---------------------------------------------------------------- input routines

def ask_db_filename():
    """Ask for the .db file name and confirm before overwriting an existing file."""
    while True:
        name = input("Database file name [tournament.db]: ").strip() or "tournament.db"
        if not name.lower().endswith(".db"):
            name += ".db"
        if os.path.exists(name):
            answer = input(f"'{name}' already exists. Overwrite it? (y/n): ").strip().lower()
            if answer != "y":
                continue
            os.remove(name)
        return name


def ask_table_names():
    """Ask for a name for each of the 7 tables. Names must be valid, unique SQL identifiers."""
    print("\nEnter a name for each table, or press Enter to keep the default.")
    chosen = {}
    used = set()
    for role, default in DEFAULT_TABLES.items():
        while True:
            name = input(f"  Table for {role} [{default}]: ").strip() or default
            if not IDENTIFIER.match(name):
                print("    Invalid name: use letters, digits and underscores only, starting with a letter.")
            elif name.lower() in used:
                print("    That name has already been used for another table.")
            elif name.lower().startswith("sqlite_"):
                print("    Names starting with 'sqlite_' are reserved by SQLite.")
            else:
                chosen[role] = name
                used.add(name.lower())
                break
    return chosen


def ask_team_names():
    """Ask for between 1 and MAX_TEAMS unique team names (max 50 characters each)."""
    print(f"\nEnter up to {MAX_TEAMS} team names. Press Enter on a blank line to finish.")
    teams = []
    while len(teams) < MAX_TEAMS:
        name = input(f"  Team {len(teams) + 1}: ").strip()
        if name == "":
            if teams:
                break
            print("    At least one team is needed.")
        elif len(name) > 50:
            print("    Team names must be 50 characters or fewer.")
        elif name.lower() in (t.lower() for t in teams):
            print("    That team name has already been entered.")
        else:
            teams.append(name)
    return teams


# ---------------------------------------------------------------- database routines

def create_tables(cur, t):
    """Create the 7 tables, parents first so every foreign key has a table to point at."""
    q = lambda name: f'"{name}"'  # quote identifiers (already validated)
    cur.executescript(f"""
        CREATE TABLE {q(t['teams'])} (
            teamID     INTEGER     NOT NULL,
            team_name  VARCHAR(50) NOT NULL UNIQUE,
            entry_type TEXT        NOT NULL CHECK (entry_type IN ('Single', 'All')),
            PRIMARY KEY (teamID)
        );
        CREATE TABLE {q(t['activities'])} (
            activityID   INTEGER NOT NULL,
            description  TEXT    NOT NULL,
            PRIMARY KEY (activityID)
        );
        CREATE TABLE {q(t['event_type'])} (
            event_typeID  INTEGER     NOT NULL,
            event_type    VARCHAR(10) NOT NULL,
            PRIMARY KEY (event_typeID)
        );
        CREATE TABLE {q(t['points'])} (
            rankID          INTEGER NOT NULL,
            points_awarded  INTEGER NOT NULL,
            PRIMARY KEY (rankID)
        );
        CREATE TABLE {q(t['competitors'])} (
            competitorID  INTEGER     NOT NULL,
            forename      VARCHAR(50) NOT NULL,
            surname       VARCHAR(50) NOT NULL,
            teamID        INTEGER     NULL,
            entry_type    TEXT        NULL CHECK (entry_type IN ('Single', 'All')),
            PRIMARY KEY (competitorID),
            FOREIGN KEY (teamID) REFERENCES {q(t['teams'])} (teamID)
        );
        CREATE TABLE {q(t['events'])} (
            eventID       INTEGER NOT NULL,
            activityID    INTEGER NOT NULL,
            event_typeID  INTEGER NOT NULL,
            event_date    DATE    NOT NULL,
            PRIMARY KEY (eventID),
            FOREIGN KEY (activityID)   REFERENCES {q(t['activities'])} (activityID),
            FOREIGN KEY (event_typeID) REFERENCES {q(t['event_type'])} (event_typeID)
        );
        CREATE TABLE {q(t['results'])} (
            eventID       INTEGER NOT NULL,
            competitorID  INTEGER NOT NULL,
            rankID        INTEGER NOT NULL,
            PRIMARY KEY (eventID, competitorID),
            FOREIGN KEY (eventID)      REFERENCES {q(t['events'])} (eventID),
            FOREIGN KEY (competitorID) REFERENCES {q(t['competitors'])} (competitorID),
            FOREIGN KEY (rankID)       REFERENCES {q(t['points'])} (rankID)
        );
    """)


def random_unique_names(count):
    """Return `count` unique (forename, surname) pairs."""
    all_pairs = [(f, s) for f in FORENAMES for s in SURNAMES]
    return random.sample(all_pairs, count)


def assign_entry_types(count):
    """Return `count` entry types, half Single and half All (shuffled).
    With an odd count the extra one is random, so both types always appear
    whenever count is 2 or more."""
    types = ["All", "Single"] * (count // 2)
    if count % 2:
        types.append(random.choice(ENTRY_TYPES))
    random.shuffle(types)
    return types


def pick_single_events(entrants, event_ids):
    """Give each Single entrant one event, spread as evenly as possible over the events."""
    shuffled = random.sample(event_ids, len(event_ids))
    return {entrant: shuffled[i % len(shuffled)] for i, entrant in enumerate(entrants)}


def populate(cur, t, team_names):
    q = lambda name: f'"{name}"'

    # Teams, each with an entry type (R8)
    team_types = assign_entry_types(len(team_names))
    teams = [(team_id, name, team_types[team_id - 1])
             for team_id, name in enumerate(team_names, start=1)]
    cur.executemany(f"INSERT INTO {q(t['teams'])} (teamID, team_name, entry_type) VALUES (?, ?, ?)",
                    teams)

    # Event types and activities
    type_ids = {"Team": 1, "Individual": 2}
    cur.executemany(f"INSERT INTO {q(t['event_type'])} (event_typeID, event_type) VALUES (?, ?)",
                    [(i, name) for name, i in type_ids.items()])
    activity_ids = {desc: i for i, desc in enumerate(ACTIVITIES, start=1)}
    cur.executemany(f"INSERT INTO {q(t['activities'])} (activityID, description) VALUES (?, ?)",
                    [(i, desc) for desc, i in activity_ids.items()])

    # Points
    # Individual ranks: rankID 1 to 20, 1st = 20 points down to 20th = 1 point
    points = [(r, NUM_INDIVIDUALS + 1 - r) for r in range(1, NUM_INDIVIDUALS + 1)]
    # Team ranks: rankID 21 to 24, 1st = 20, 2nd = 15, 3rd = 10, 4th = 5
    points += [(TEAM_RANK_OFFSET + place, pts) for place, pts in enumerate(TEAM_POINTS, start=1)]
    cur.executemany(f"INSERT INTO {q(t['points'])} (rankID, points_awarded) VALUES (?, ?)", points)

    # Competitors: 5 per team (entry type NULL, it comes from the team),
    # then 20 individuals with teamID NULL and their own entry type
    names = random_unique_names(len(team_names) * MEMBERS_PER_TEAM + NUM_INDIVIDUALS)
    individual_types = assign_entry_types(NUM_INDIVIDUALS)
    competitors = []
    cid = 1
    for team_id in range(1, len(team_names) + 1):
        for _ in range(MEMBERS_PER_TEAM):
            forename, surname = names[cid - 1]
            competitors.append((cid, forename, surname, team_id, None))
            cid += 1
    for i in range(NUM_INDIVIDUALS):
        forename, surname = names[cid - 1]
        competitors.append((cid, forename, surname, None, individual_types[i]))
        cid += 1
    cur.executemany(f"INSERT INTO {q(t['competitors'])} "
                    f"(competitorID, forename, surname, teamID, entry_type) "
                    f"VALUES (?, ?, ?, ?, ?)", competitors)

    # Events: one per day in June 2026
    events = [(i, activity_ids[desc], type_ids[etype], f"2026-06-{EVENT_START_DAY + i - 1:02d}")
              for i, (desc, etype) in enumerate(EVENTS, start=1)]
    cur.executemany(f"INSERT INTO {q(t['events'])} (eventID, activityID, event_typeID, event_date) "
                    f"VALUES (?, ?, ?, ?)", events)
    team_events = [e[0] for e in events if e[2] == type_ids["Team"]]
    individual_events = [e[0] for e in events if e[2] == type_ids["Individual"]]

    # Who enters which event (R8): All entrants enter every event of their
    # type, Single entrants enter exactly one
    team_single = pick_single_events([tm[0] for tm in teams if tm[2] == "Single"], team_events)
    individuals = [c for c in competitors if c[3] is None]
    indiv_single = pick_single_events([c[0] for c in individuals if c[4] == "Single"],
                                      individual_events)

    # Results: entrants in each event are placed in a random order and ranked
    # 1st, 2nd, 3rd... Team members all share their team's placing.
    results = []
    for event_id in team_events:
        entrants = [tm[0] for tm in teams
                    if tm[2] == "All" or team_single.get(tm[0]) == event_id]
        for place, team_id in enumerate(random.sample(entrants, len(entrants)), start=1):
            for c in competitors:
                if c[3] == team_id:
                    results.append((event_id, c[0], TEAM_RANK_OFFSET + place))
    for event_id in individual_events:
        entrants = [c[0] for c in individuals
                    if c[4] == "All" or indiv_single.get(c[0]) == event_id]
        for rank, comp_id in enumerate(random.sample(entrants, len(entrants)), start=1):
            results.append((event_id, comp_id, rank))
    cur.executemany(f"INSERT INTO {q(t['results'])} (eventID, competitorID, rankID) VALUES (?, ?, ?)",
                    results)


def show_summary(cur, t):
    q = lambda name: f'"{name}"'
    print("\nRecords per table:")
    for role, name in t.items():
        count = cur.execute(f"SELECT COUNT(*) FROM {q(name)}").fetchone()[0]
        print(f"  {name:<20} {count:>4}")

    print("\nTeam standings (points from team events, counted once per team):")
    rows = cur.execute(f"""
        SELECT tm.team_name, SUM(p.points_awarded) / {MEMBERS_PER_TEAM} AS total
        FROM {q(t['results'])} r
        JOIN {q(t['competitors'])} c ON c.competitorID = r.competitorID
        JOIN {q(t['teams'])} tm      ON tm.teamID = c.teamID
        JOIN {q(t['points'])} p      ON p.rankID = r.rankID
        GROUP BY tm.teamID
        ORDER BY total DESC
    """).fetchall()
    for name, total in rows:
        print(f"  {name:<30} {total:>4}")

    print("\nEntry types (R8):")
    for name, etype in cur.execute(
            f"SELECT team_name, entry_type FROM {q(t['teams'])} ORDER BY teamID"):
        print(f"  {name:<30} {etype}")
    single, all_ = cur.execute(f"""
        SELECT SUM(entry_type = 'Single'), SUM(entry_type = 'All')
        FROM {q(t['competitors'])} WHERE teamID IS NULL
    """).fetchone()
    print(f"  Individuals: {single} Single, {all_} All")

    # R8 check: Single entrants need 1 result, All entrants need 5
    events_per_type = len(EVENTS) // 2
    wrong = cur.execute(f"""
        SELECT COUNT(*) FROM (
            SELECT IFNULL(tm.entry_type, c.entry_type) AS etype,
                   COUNT(r.eventID) AS entered
            FROM {q(t['competitors'])} c
            LEFT JOIN {q(t['teams'])} tm  ON tm.teamID = c.teamID
            LEFT JOIN {q(t['results'])} r ON r.competitorID = c.competitorID
            GROUP BY c.competitorID
        )
        WHERE (etype = 'Single' AND entered <> 1)
           OR (etype = 'All' AND entered <> {events_per_type})
    """).fetchone()[0]
    print(f"  Competitors breaking R8: {wrong}")

    print("\nTop 5 individuals:")
    rows = cur.execute(f"""
        SELECT c.forename || ' ' || c.surname, SUM(p.points_awarded) AS total
        FROM {q(t['results'])} r
        JOIN {q(t['competitors'])} c ON c.competitorID = r.competitorID
        JOIN {q(t['points'])} p      ON p.rankID = r.rankID
        WHERE c.teamID IS NULL
        GROUP BY c.competitorID
        ORDER BY total DESC
        LIMIT 5
    """).fetchall()
    for name, total in rows:
        print(f"  {name:<30} {total:>4}")


# ---------------------------------------------------------------- main program

def main():
    print("=== Tournament database builder ===")
    db_file = ask_db_filename()
    tables = ask_table_names()
    teams = ask_team_names()

    conn = sqlite3.connect(db_file)
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        cur = conn.cursor()
        create_tables(cur, tables)
        populate(cur, tables, teams)
        conn.commit()
        show_summary(cur, tables)
        print(f"\nDatabase saved as '{os.path.abspath(db_file)}'")
    except sqlite3.Error as e:
        conn.rollback()
        print(f"\nDatabase error: {e}")
    finally:
        conn.close()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback

        traceback.print_exc()
    finally:
        input("\nPress Enter to exit...")