import random
from datetime import datetime, timedelta

# Config
GUIDS = [
    "A5DCAC57-1BBC-4544-B6F3-59956ECB4A8D", "F9D68E66-CECC-46F8-8A5B-5B4BB9C1E746", "A7583AFF-FDF6-4836-965F-5D14F0006713", "DDF8CA5B-E4A8-4B63-99B3-5D3205EAEA14", "0E40DFCD-B3E4-4E74-BD1C-5EA042886FA8", "86534FEB-96BA-4632-8368-6307DA4D5331", "79CD43D4-95EB-4D43-A63F-63E22CD0CDFB", "676F41E6-B911-42C6-802A-648153BCB1BA", "BF51F976-5B08-403B-A6A1-66AD435DB3EB", "1940F15D-26DB-4BD2-8F08-6EDE7B9AEBFC", "E2B2A7FA-16D3-492B-B18F-712E8A262228", "057B6D06-46AA-4290-A9C2-74DD0669F3D1", "88FF6D00-3697-4398-9EA1-792734A129B0", "4942279B-C7BB-4F05-97FB-7CB9D6C8BC5E", "5B109866-0DFD-46F2-8C72-7D851882C6F8", "EEC68F05-EF42-4D3E-82C6-7F4FA505CE86"
]

NUM_DAYS = 10
TODAY = datetime.now()

def generate_insert():
    inserts = []

    for customer_guid in GUIDS:   # loop directly over your GUIDs
        for i in range(NUM_DAYS):
            date = TODAY - timedelta(days=i)

            year = date.year
            month = date.month
            day = date.day

            correct_count = random.randint(0, 5)
            wrong_count = random.randint(0, 2) if correct_count > 0 else 0

            update_time = date.strftime('%Y-%m-%d 12:00:00')
            data_date = date.strftime('%Y-%m-%d')

            sql = f"""
INSERT INTO [QuizSystem].[dbo].[UserExamRecords]
([CustomerGuid], [ExamId], [Year], [Month], [Day],
 [CorrectCount], [WrongCount], [UpdateTime], [DataDate])
VALUES
('{customer_guid}', 1, {year}, {month}, {day},
 {correct_count}, {wrong_count}, '{update_time}', '{data_date}');
""".strip()

            inserts.append(sql)

    return inserts


if __name__ == "__main__":
    sql_statements = generate_insert()

    for stmt in sql_statements:
        print(stmt)

    with open("user_exam_records.sql", "w") as f:
        f.write("\n\n".join(sql_statements))