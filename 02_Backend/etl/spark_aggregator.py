"""PySpark batch aggregation over historical data (10,000+ rows).

Needs: pip install -r requirements-etl.txt   (and Java 11/17 on PATH)

Cricket (ball-by-ball CSV from the Cricsheet archive) -> season-wise team runs, top batters.
Football (games.parquet/csv) -> season-wise averages, home win bias.
Cricket venue win-bias comes from match_info.csv.

    python -m etl.spark_aggregator cricket-balls path/to/ball_by_ball_ipl.csv
    python -m etl.spark_aggregator cricket-venues path/to/match_info.csv
    python -m etl.spark_aggregator football path/to/games.parquet
Outputs: data/processed/spark_<job>.csv and a table printed to the terminal.
"""
import argparse
import os


def session():
    from pyspark.sql import SparkSession

    return (SparkSession.builder.appName("SportSphereAggregator").master("local[*]")
            .config("spark.sql.shuffle.partitions", "8").getOrCreate())


def _save(df, job, out_dir):
    # Outputs are small aggregates, so collect and write with pandas. This avoids Spark's
    # Hadoop file writer, which needs winutils on Windows.
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"spark_{job}.csv")
    pdf = df.toPandas()
    pdf.to_csv(path, index=False)
    print(f"\nrows in output: {len(pdf):,}  -> {path}")


def cricket_balls(spark, path, out_dir):
    from pyspark.sql import functions as F

    d = spark.read.csv(path, header=True, inferSchema=False)
    d = (d.withColumn("runs_off_bat", F.col("runs_off_bat").cast("int"))
          .withColumn("extras", F.col("extras").cast("int"))
          .fillna({"runs_off_bat": 0, "extras": 0})
          .withColumn("season_year", F.regexp_extract("season", r"(\d{4})", 1).cast("int")))
    d = d.withColumn("total", F.col("runs_off_bat") + F.col("extras"))
    print(f"ball-by-ball rows: {d.count():,}")
    team_season = (d.groupBy("batting_team", "season_year")
                   .agg(F.countDistinct("match_id").alias("matches"), F.sum("total").alias("runs"),
                        F.sum(F.when(F.col("player_dismissed").isNotNull(), 1).otherwise(0)).alias("wickets_lost"))
                   .withColumn("avg_runs_per_match", F.round(F.col("runs") / F.col("matches"), 2))
                   .orderBy("season_year", F.desc("runs")))
    team_season.show(20, truncate=False)
    _save(team_season, "cricket_team_season", out_dir)
    top = (d.groupBy("striker").agg(F.sum("runs_off_bat").alias("runs"), F.count("*").alias("balls"))
           .withColumn("strike_rate", F.round(100 * F.col("runs") / F.col("balls"), 2))
           .filter("balls >= 300").orderBy(F.desc("runs")).limit(50))
    top.show(10, truncate=False)
    _save(top, "cricket_top_batters", out_dir)


def cricket_venues(spark, path, out_dir):
    from pyspark.sql import functions as F

    m = spark.read.csv(path, header=True).filter(F.col("winner").isNotNull() & F.col("venue").isNotNull())
    # bat-first side wins = winner == team1 only if team1 batted first; use toss as the proxy for who bats first
    m = m.withColumn("toss_won_match", (F.col("toss_winner") == F.col("winner")).cast("int"))
    v = (m.groupBy("venue").agg(F.count("*").alias("matches"),
                                F.round(100 * F.avg("toss_won_match"), 1).alias("toss_winner_win_pct"))
         .filter("matches >= 20").orderBy(F.desc("matches")))
    v.show(20, truncate=False)
    _save(v, "cricket_venue_bias", out_dir)


def football(spark, path, out_dir):
    from pyspark.sql import functions as F

    g = spark.read.parquet(path) if path.endswith(".parquet") else spark.read.csv(path, header=True, inferSchema=True)
    g = g.select("home", "away", "date", "gh", "ga").dropna().withColumn("year", F.year(F.to_date("date")))
    print(f"football rows: {g.count():,}")
    season = (g.groupBy("year").agg(F.count("*").alias("matches"), F.round(F.avg(F.col("gh") + F.col("ga")), 3).alias("avg_goals"),
                                    F.round(100 * F.avg((F.col("gh") > F.col("ga")).cast("int")), 1).alias("home_win_pct"))
              .orderBy("year"))
    season.show(20, truncate=False)
    _save(season, "football_season", out_dir)
    home = g.select(F.col("home").alias("team"), F.col("gh").alias("gf"), F.col("ga").alias("ag"))
    away = g.select(F.col("away").alias("team"), F.col("ga").alias("gf"), F.col("gh").alias("ag"))
    teams = (home.unionByName(away).groupBy("team")
             .agg(F.count("*").alias("matches"), F.round(F.avg("gf"), 2).alias("avg_scored"), F.round(F.avg("ag"), 2).alias("avg_conceded"))
             .filter("matches >= 100").orderBy(F.desc("avg_scored")).limit(100))
    _save(teams, "football_team_strength", out_dir)


JOBS = {"cricket-balls": cricket_balls, "cricket-venues": cricket_venues, "football": football}

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("job", choices=JOBS)
    ap.add_argument("path")
    ap.add_argument("--out-dir", default="data/processed")
    a = ap.parse_args()
    spark = session()
    try:
        JOBS[a.job](spark, a.path, a.out_dir)
    finally:
        spark.stop()
