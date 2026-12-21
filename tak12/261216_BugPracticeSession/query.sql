USE [QuizSystem]
GO

DECLARE	@return_value int

EXEC	@return_value = [dbo].[GetTopicQuestionsForPracticeSession]
		@examId = 92,
		@userGuid = 'E7B564C2-EBD7-42E4-8B7D-36E4DDA701C0',
		@isAdmin = 1,
		@topics = '414,425,429,428,427'

SELECT	'Return Value' = @return_value

GO
