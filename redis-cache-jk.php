<?php
/**
 * Plugin Name: Redis Object Cache JK
 * Plugin URI: https://github.com/abpin/redis-cache-jk
 * Description: JK fork of Redis Object Cache 3.1.1 by Till Krüss, with performance changes and fixes. A persistent object cache backend powered by Redis. Supports Predis, PhpRedis, Relay, replication, sentinels, clustering and WP-CLI.
 * Version: 3.1.1.1
 * Text Domain: redis-cache
 * Domain Path: /languages
 * Network: true
 * Requires PHP: 7.2
 * Author: Till Krüss
 * Author URI: https://objectcache.pro
 * Update URI: false
 * License: GPLv3
 * License URI: http://www.gnu.org/licenses/gpl-3.0.html
 *
 * Modified 2026-12-11 as the "JK" fork: performance changes and bug fixes,
 * see the changelog in readme.txt. Based on Redis Object Cache 3.1.1,
 * copyright Till Krüss, licensed under the GPLv3.
 *
 * `Update URI: false` keeps WordPress from replacing this fork with an update of
 * the original plugin. The `Plugin URI` must differ from the original's, and match
 * the one in `includes/object-cache.php`: it is how each plugin tells its own
 * `object-cache.php` drop-in apart.
 *
 * @package RhubarbGroup/RedisCache
 */

defined( 'ABSPATH' ) || exit;

/**
 * Whether the original Redis Object Cache plugin is active.
 *
 * It declares the same classes and constants as this fork, so the two cannot run together.
 * Active plugins load in alphabetical order, which puts this fork first, so the original
 * would fail with a fatal error. Instead, this fork stands down while the original is active.
 *
 * @return bool
 */
function redis_cache_jk_original_is_active() {
    if ( defined( 'WP_REDIS_FILE' ) ) {
        return true;
    }

    $original = 'redis-cache/redis-cache.php';

    // A deleted plugin can stay in the active list, and WordPress then skips it. So does this
    // check, or the fork would stand down for a plugin that never loads.
    if ( ! file_exists( WP_PLUGIN_DIR . '/' . $original ) ) {
        return false;
    }

    if ( in_array( $original, (array) get_option( 'active_plugins', [] ), true ) ) {
        return true;
    }

    if ( ! is_multisite() ) {
        return false;
    }

    $network_plugins = (array) get_site_option( 'active_sitewide_plugins', [] );

    return isset( $network_plugins[ $original ] );
}

if ( redis_cache_jk_original_is_active() ) {
    $redis_cache_jk_notice = function () {
        printf(
            '<div class="notice notice-error"><p>%s</p></div>',
            esc_html__( 'Redis Object Cache JK is not running because the original Redis Object Cache plugin is active. Deactivate Redis Object Cache to use the JK fork.', 'redis-cache' )
        );
    };

    add_action( 'admin_notices', $redis_cache_jk_notice );
    add_action( 'network_admin_notices', $redis_cache_jk_notice );

    return;
}

define( 'WP_REDIS_FILE', __FILE__ );
define( 'WP_REDIS_BASENAME', plugin_basename( WP_REDIS_FILE ) );
define( 'WP_REDIS_PLUGIN_DIR', plugin_dir_url( WP_REDIS_FILE ) );

if ( ! defined( 'WP_REDIS_PLUGIN_PATH' ) ) {
    define( 'WP_REDIS_PLUGIN_PATH', __DIR__ );
}

$meta = get_file_data( WP_REDIS_FILE, [ 'Version' => 'Version' ] );

define( 'WP_REDIS_VERSION', $meta['Version'] );

require_once WP_REDIS_PLUGIN_PATH . '/includes/class-autoloader.php';

$autoloader = new Rhubarb\RedisCache\Autoloader();
$autoloader->register();
$autoloader->add_namespace( 'Rhubarb\RedisCache', WP_REDIS_PLUGIN_PATH . '/includes' );

if ( defined( 'WP_CLI' ) && WP_CLI && ! defined( 'RedisCachePro\Version' ) && ! defined( 'ObjectCachePro\Version' ) ) {
    add_action(
        'plugins_loaded',
        function () {
            WP_CLI::add_command( 'redis', Rhubarb\RedisCache\CLI\Commands::class );
        }
    );
}

register_activation_hook(
    WP_REDIS_FILE,
    [ Rhubarb\RedisCache\Plugin::class, 'on_activation' ]
);

Rhubarb\RedisCache\Plugin::instance();

if ( ! function_exists( 'redis_object_cache' ) ) {
    /**
     * Returns the plugin instance.
     *
     * @return Rhubarb\RedisCache\Plugin
     */
    function redis_object_cache() {
        return Rhubarb\RedisCache\Plugin::instance();
    }
}
