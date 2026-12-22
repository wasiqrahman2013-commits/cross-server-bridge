package net.nexelmc.control;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import org.bukkit.Bukkit;
import org.bukkit.plugin.java.JavaPlugin;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Set;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * Outbound-only NexelMC diagnostic agent.
 * This build intentionally accepts ONLY four exact, read-only commands.
 * It does not expose an inbound port or accept command arguments.
 */
public final class NexelControlBridge extends JavaPlugin {
    private static final Set<String> ALLOWED_DIAGNOSTICS =
            Set.of("list", "tps", "version", "plugins");

    private HttpClient http;
    private String endpoint;
    private String token;
    private String serverId;
    private final AtomicBoolean polling = new AtomicBoolean(false);

    @Override
    public void onEnable() {
        saveDefaultConfig();
        endpoint = getConfig().getString("controller-url", "").trim().replaceAll("/+$", "");
        token = getConfig().getString("agent-token", "").trim();
        serverId = getConfig().getString("server-id", "nexelmc-main").trim();

        if (endpoint.isBlank() || token.length() < 32 || !endpoint.startsWith("https://")) {
            getLogger().severe("Disabled: configure an HTTPS controller URL and a strong private agent token.");
            Bukkit.getPluginManager().disablePlugin(this);
            return;
        }

        http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();
        Bukkit.getScheduler().runTaskTimerAsynchronously(this, this::poll, 40L, 40L);
        getLogger().info("Enabled. Outbound HTTPS heartbeat active; diagnostics are exact-command allowlisted.");
    }

    private void poll() {
        if (!polling.compareAndSet(false, true)) return;
        try {
            JsonObject body = new JsonObject();
            body.addProperty("server_id", serverId);
            body.addProperty("online_players", Bukkit.getOnlinePlayers().size());
            body.addProperty("max_players", Bukkit.getMaxPlayers());
            body.addProperty("minecraft_version", Bukkit.getMinecraftVersion());

            HttpRequest request = HttpRequest.newBuilder(URI.create(endpoint + "/api/v1/agent/poll"))
                    .timeout(Duration.ofSeconds(8))
                    .header("Authorization", "Bearer " + token)
                    .header("Content-Type", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(body.toString(), StandardCharsets.UTF_8))
                    .build();

            HttpResponse<String> response = http.send(request, HttpResponse.BodyHandlers.ofString());
            if (response.statusCode() != 200) {
                getLogger().fine("Controller heartbeat rejected: HTTP " + response.statusCode());
                return;
            }

            JsonObject result = JsonParser.parseString(response.body()).getAsJsonObject();
            if (!result.has("command") || result.get("command").isJsonNull()) return;

            String command = result.get("command").getAsString().trim().toLowerCase();
            if (!ALLOWED_DIAGNOSTICS.contains(command)) {
                getLogger().warning("Rejected controller command outside the exact diagnostic allowlist.");
                return;
            }

            Bukkit.getScheduler().runTask(this,
                    () -> Bukkit.dispatchCommand(Bukkit.getConsoleSender(), command));
        } catch (Exception ex) {
            getLogger().fine("Controller poll failed: " + ex.getClass().getSimpleName());
        } finally {
            polling.set(false);
        }
    }

    @Override
    public void onDisable() {
        getLogger().info("Disabled.");
    }
}