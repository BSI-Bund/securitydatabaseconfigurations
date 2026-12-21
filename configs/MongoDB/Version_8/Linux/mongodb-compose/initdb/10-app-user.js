// The official entrypoint runs this file only for a new data directory.
const database = process.env.MONGO_INITDB_DATABASE;
if (["admin", "local", "config"].includes(database)) {
  throw new Error("Select a non-system application database");
}
db.getSiblingDB(database).createUser({
  user: process.env.MONGO_APP_USER,
  pwd: process.env.MONGO_APP_PASSWORD,
  mechanisms: ["SCRAM-SHA-256"],
  roles: [{role: "readWrite", db: database}]
});
