
import json


def load_sample_jobs():

    with open("data/sample_jobs.json", "r") as file:
        jobs = json.load(file)

    return jobs


if __name__ == "__main__":

    jobs = load_sample_jobs()

    print("Total sample jobs:", len(jobs))

    for job in jobs:
        print(job["title"], "-", job["company"])
