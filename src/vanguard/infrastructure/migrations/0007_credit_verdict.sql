-- Level 06 additive: persist owner verdict on credit dossier
ALTER TABLE credit_dossier ADD COLUMN owner_verdict TEXT NOT NULL DEFAULT '';
