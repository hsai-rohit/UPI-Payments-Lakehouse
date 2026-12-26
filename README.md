# UPI-Payments-Lakehouse
End-to-end data engineering project (in progress): simulated UPI payments and complaints flow from PostgreSQL through Azure Data Factory, ADLS and Databricks (PySpark, Delta Lake) to Power BI dashboards on payment failures, merchant performance and complaints.

## Development setup

The project is developed in GitHub Codespaces. Each person works in their own codespace, which starts with Python 3.12 and PostgreSQL 17.

1. On the repository page, choose **Code**, then **Codespaces**, then **Create codespace on main**. The first start takes a few minutes.
2. When the terminal is ready, check the setup with `python -m pytest`.
3. Type `psql` to open the database. It needs no password or other arguments.

Each codespace has its own database. Code is shared through Git, but rows in the database are not, so anything the other person needs, such as table definitions, should be a file in the repository.

### Working together

1. Start from the latest code: `git switch main`, then `git pull`.
2. Make a branch for one piece of work: `git switch -c your-branch-name`.
3. Commit, run `git push -u origin your-branch-name`, and open a pull request for the other person to review.

### Keeping secrets out

This repository is public. The password in `.devcontainer/docker-compose.yml` only opens the practice database inside a codespace. Never commit cloud credentials such as Azure or Databricks keys. Save them as [Codespaces secrets](https://github.com/settings/codespaces) in your own GitHub account, or in a `.env` file, which Git ignores here.

Stop your codespace when you finish for the day, because running time counts against your free monthly hours.

## Generate the source data

```
python data_generator/generate_data.py
```

This creates four tables in your PostgreSQL database and fills them with 90 days of made-up data. Each run drops the tables and builds them again, and the same seed always gives the same data.

| Table | What one row is |
| --- | --- |
| `customers` | A person who pays |
| `merchants` | A shop that gets paid |
| `payments` | One payment attempt, with its status and failure reason |
| `complaints` | A message from a customer about a payment |

Some records are wrong on purpose: duplicates, negative amounts, missing customers, unknown merchants, future dates, untidy status values and empty complaint texts. The script prints how many of each it added, so the cleaning step can be checked against those numbers.

The table definitions are in `sql/create_tables.sql`. Use `--payments 200000` for more payments, or `--seed 7` for different data.
