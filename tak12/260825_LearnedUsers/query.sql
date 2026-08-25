WITH UserWithStreaks AS
(
    SELECT
        u.EmailAddress,
        u.Guid AS CustomerId,
        u.Id AS UserId,
        us.MaxStreak,
        us.Streak,
        us.LastLearnedDate
    FROM AbpUsers u
    INNER JOIN UserStreaks us
        ON us.UserId = u.Id
    WHERE us.LastLearnedDate >= '2026-07-08 00:00:00'
      AND us.MaxStreak >= 45
),

RankedAttempts AS
(
    SELECT
        qa.Id AS QuizAttemptId,
        qa.CustomerId,
        qa.QuizAttemptName AS AttemptName,
        qa.AttemptPoint,
        qa.AttemptType,
        qa.StartTimeUtc,
        qa.FinishTimeUtc,
        qa.UpdateTimeUtc,

        ROW_NUMBER() OVER
        (
            PARTITION BY
                qa.CustomerId,
                qa.AttemptType,
                qa.QuizAttemptName

            ORDER BY
                qa.StartTimeUtc,
                qa.Id
        ) AS AttemptRank

    FROM QuizAttempts qa

    WHERE qa.UpdateTimeUtc >= '{startdateutc}'
      AND qa.UpdateTimeUtc < '{enddateutc}'

      AND
      (
          qa.AttemptType != 2
          OR
          (
              qa.AttemptType = 2
              AND qa.FinishTimeUtc IS NOT NULL
          )
      )
),

Type1And3AttemptPoint AS
(
    SELECT
        qaq.QuizAttemptId,

        ROUND(
            AVG(
                CAST(qaq.CorrectFraction AS DECIMAL(18, 6))
            ) * 10, 1
        ) AS AttemptPoint

    FROM QuizAttemptQuestions qaq

    INNER JOIN RankedAttempts ra
        ON ra.QuizAttemptId = qaq.QuizAttemptId

    WHERE ra.AttemptType IN (1, 3)
      AND qaq.IsParent = 0

    GROUP BY qaq.QuizAttemptId
),

Attempts AS
(
    SELECT
        ra.QuizAttemptId,
        ra.CustomerId,
        ra.AttemptName,
        ra.UpdateTimeUtc,

        CASE
            WHEN ra.AttemptType IN (1, 3)
                THEN t13.AttemptPoint
            ELSE ra.AttemptPoint
        END AS AttemptPoint

    FROM RankedAttempts ra

    LEFT JOIN Type1And3AttemptPoint t13
        ON t13.QuizAttemptId = ra.QuizAttemptId

    WHERE
        ra.AttemptType != 2
        OR ra.AttemptRank = 1
)

SELECT
    uws.EmailAddress,
    uws.Streak,
    uws.MaxStreak,

    a.QuizAttemptId,
    a.AttemptName,
    a.AttemptPoint,
    DATEADD(HOUR, 7, a.UpdateTimeUtc) AS AttemptAt

FROM UserWithStreaks uws

LEFT JOIN Attempts a
    ON a.CustomerId = uws.CustomerId

WHERE a.AttemptPoint > 0

ORDER BY
    uws.EmailAddress,
    a.AttemptName,
    a.QuizAttemptId;