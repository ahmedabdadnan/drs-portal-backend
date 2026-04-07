
NOTE: Enterprise rule:

**Domain methods never return error strings. They raise.**

- Create the Figma Prompt for generating the UI 
	- Ok based on the Django application We are building I want you to Write a detailed Description as a Prompt for Chatgpt to create the UI desing for (Admin dashboard), (User protal pages ), with featurstic design theme supports dark and light them , for dark the colors are purple and black , for light are white and the text is purple too
	  
- Create The description for the Project manager Responsablites 
- Send the specs of the server 
- Break down your tasks with AI project manager 
- Revisit some details with the Company 
	- Ask about the nullablity of some field and tell gpt from now on if he suggest a field in a model, how should clarify some standard constrains and data type for the field
	- Check the default language field with gpt again 
	- Ask more about the Domain Event that must be emitted by the model 
- Write Unit tests for the Domain methods with AI 
- Later think about host 
### Reminders 2 (Company & Project)
- Create the ProjectMembership Entity [[Projects App]]
- Review Project Domain Methods [[Projects App]]
- Create ProjectCompanyAccess Domain Methods [[Projects App]]
- Create 

### Side effects of actions and state transitions 
- Option 1 (simple): transaction.on_commit + Celery task
- Option 2 (recommended): Domain Events + Transactional Outbox
- 