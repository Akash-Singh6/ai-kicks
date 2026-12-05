const MISSING_CONFIG =
  "Add SUPABASE_URL and SUPABASE_ANON_KEY to a .env file in the project root, then restart the server. In Supabase, create a staff user and a public Storage bucket named product-images that authenticated users can upload to.";

async function loadKickzConfig() {
  const response = await fetch("/api/config");
  if (!response.ok) throw new Error("Could not load app config.");
  return response.json();
}

function createKickzClient(config) {
  if (!window.supabase?.createClient) {
    throw new Error("The sign-in library failed to load. Check the network and refresh.");
  }
  if (!config.supabaseUrl || !config.supabaseAnonKey) {
    const error = new Error(MISSING_CONFIG);
    error.code = "missing-config";
    throw error;
  }
  return window.supabase.createClient(config.supabaseUrl, config.supabaseAnonKey, {
    auth: {
      persistSession: true,
      autoRefreshToken: true,
      detectSessionInUrl: true,
    },
  });
}
