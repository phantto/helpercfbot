```mermaid
flowchart
    /start --> b[приветствие
    кнопки] --> commands --> start
    commands --> help --> h["/start
    /help
    /addbot
    /list
    /support"]
    b[приветствие
    кнопки] --> menu --> m["Главное меню"] --> addbot
    m["Главное меню"] --> l[list\nmybots]
    commands --> addbot --> bot
    commands --> l[list\nmybots] --> bots --> bot --> settings
    commands --> support --> send_question
    commands --> subscription
    addbot -- no other services (Livegram and etc) --> get_token --> set_script --> bot
    bot --> stats --> users --> return
    settings --> broadcast --> get_broadcast --> send_broadcast
    settings --> off_bot --> d["are you sure?"]
    settings --> on_bot --> off_bot
    settings --> return --> l["list\nmybots"]
    settings --> ban_list --> b["ban\nunban"]
    settings --> unban
    settings --> welcome_message --> add_welcome_message --> delete_welcome_message
    welcome_message --> delete_welcome_message
    settings --> bot_group
    settings --> caption --> set_caption --> send_caption
    settings --> channel --> set_channel
    channel --> delete_channel
    settings --> takes_cooldown
    settings --> schedule --> schedule_cooldown
    settings --> sent_take --> delete_sent_take_message
    settings --> message --> get_username --> send_message --> message_sent
```