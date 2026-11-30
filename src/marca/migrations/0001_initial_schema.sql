-- Initial schema (formerly schema.sql).
-- IF NOT EXISTS / OR REPLACE make this safe to apply to databases that were
-- created before migrations were introduced.
CREATE TABLE IF NOT EXISTS userAccounts (
  userID INT AUTO_INCREMENT PRIMARY KEY,
  email VARCHAR(255) NOT NULL UNIQUE,
  password VARCHAR(512) NOT NULL
);
CREATE TABLE IF NOT EXISTS `FullText` (
  FullText_ID INT AUTO_INCREMENT PRIMARY KEY,
  title VARCHAR(512),
  full_text LONGTEXT,
  text_tokenized LONGTEXT
);
CREATE TABLE IF NOT EXISTS user_FullText_assoc (
  userID INT NOT NULL,
  FullTextID INT NOT NULL
);
CREATE TABLE IF NOT EXISTS Delims (
  fulltext_ID INT NOT NULL,
  paragraph_delims LONGTEXT,
  sentence_delims LONGTEXT,
  highlight_delims LONGTEXT,
  word_delims LONGTEXT
);
CREATE TABLE IF NOT EXISTS text_highlights_assoc (
  text_highlights_ID INT AUTO_INCREMENT PRIMARY KEY,
  FullTextID INT NOT NULL,
  highlight_start INT,
  highlight_end INT,
  userRating VARCHAR(16),
  userNotes TEXT
);
CREATE OR REPLACE VIEW FullTextObject AS
  SELECT ft.FullText_ID, ft.title, ft.full_text, a.userID,
         d.paragraph_delims, d.sentence_delims, d.highlight_delims, d.word_delims
  FROM `FullText` ft
  LEFT JOIN user_FullText_assoc a ON a.FullTextID = ft.FullText_ID
  LEFT JOIN Delims d ON d.fulltext_ID = ft.FullText_ID;
