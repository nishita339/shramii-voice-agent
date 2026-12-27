CREATE TABLE IF NOT EXISTS customers (
  id text PRIMARY KEY, name text NOT NULL, do_not_call boolean NOT NULL DEFAULT false
);
CREATE TABLE IF NOT EXISTS technicians (name text PRIMARY KEY);
CREATE TABLE IF NOT EXISTS visits (
  day date, id text, customer text NOT NULL REFERENCES customers,
  original_tech text REFERENCES technicians, original_slot time,
  status text NOT NULL, PRIMARY KEY(day,id), UNIQUE(day,customer)
);
CREATE TABLE IF NOT EXISTS waiting_list (
  day date, visit text, position int NOT NULL, requested time NOT NULL, status text NOT NULL,
  PRIMARY KEY(day,visit), UNIQUE(day,position), FOREIGN KEY(day,visit) REFERENCES visits
);
CREATE TABLE IF NOT EXISTS call_responses (
  event_id text PRIMARY KEY, day date NOT NULL, visit text NOT NULL, keypress text,
  outcome text NOT NULL, reason text NOT NULL, logged_at timestamptz DEFAULT now(),
  FOREIGN KEY(day,visit) REFERENCES visits
);
CREATE TABLE IF NOT EXISTS schedule (
  day date, tech text REFERENCES technicians, slot time, visit text NOT NULL,
  dispatch boolean NOT NULL, reason text NOT NULL,
  PRIMARY KEY(day,tech,slot), UNIQUE(day,visit), FOREIGN KEY(day,visit) REFERENCES visits
);
CREATE TABLE IF NOT EXISTS outbox (
  event_id text PRIMARY KEY, payload jsonb NOT NULL
);
