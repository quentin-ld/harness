<?php
/**
 * {{PROJECT_NAME}} — enqueues and nothing else.
 *
 * Zero JavaScript by design: this file registers styles, loads the text
 * domain, and stops. A project may add a script later; the scaffold does not.
 *
 * Design values live in theme.json. This file never hardcodes one.
 *
 * @package {{PROJECT_TEXT_DOMAIN}}
 */

declare( strict_types = 1 );

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

/**
 * The theme's text domain, loaded so every __() in the patterns is
 * translatable from day one (the door stays open for a second language).
 */
add_action(
	'after_setup_theme',
	static function (): void {
		load_theme_textdomain( '{{PROJECT_TEXT_DOMAIN}}', get_theme_file_path( 'languages' ) );
	}
);

/**
 * One stylesheet source, resolved to its minified sibling when it exists and
 * SCRIPT_DEBUG is off. The minified files are built in the container and
 * never committed.
 *
 * The version is ALWAYS the theme's own version — wp_enqueue_style's default
 * is the WordPress version, and with it a theme update never busts the
 * browser cache. That rule is the one thing this helper may not drop.
 *
 * @param string $file Path relative to the theme root.
 * @return array{src: string, path: string, ver: string} Enqueue arguments.
 */
function {{PROJECT_FUNCTION_PREFIX}}_style_source( string $file ): array {
	$version = wp_get_theme()->get( 'Version' );
	$source  = $file;

	if ( ! ( defined( 'SCRIPT_DEBUG' ) && SCRIPT_DEBUG ) ) {
		$minified = substr( $file, 0, -4 ) . '.min.css';
		if ( file_exists( get_theme_file_path( $minified ) ) ) {
			$source = $minified;
		}
	}

	return array(
		'src'  => get_theme_file_uri( $source ),
		'path' => get_theme_file_path( $source ),
		'ver'  => is_string( $version ) && '' !== $version ? $version : '0.0.0',
	);
}

/**
 * Per-block stylesheets, registered with `path` so small files are inlined by
 * WordPress, and always with the theme's version as `ver`.
 *
 * The block list is the contract: one entry per file under assets/blocks/.
 *
 * @return array<string, string> Block name => stylesheet path, theme-relative.
 */
function {{PROJECT_FUNCTION_PREFIX}}_block_styles(): array {
	return array(
		'core/button'     => 'assets/blocks/core-button.css',
		'core/navigation' => 'assets/blocks/core-navigation.css',
	);
}

add_action(
	'wp_enqueue_scripts',
	static function (): void {
		$global = {{PROJECT_FUNCTION_PREFIX}}_style_source( 'assets/css/global.css' );
		wp_enqueue_style(
			'{{PROJECT_TEXT_DOMAIN}}-global',
			$global['src'],
			array(),
			$global['ver']
		);
	}
);

add_action(
	'init',
	static function (): void {
		foreach ( {{PROJECT_FUNCTION_PREFIX}}_block_styles() as $block => $file ) {
			$source = {{PROJECT_FUNCTION_PREFIX}}_style_source( $file );
			wp_enqueue_block_style(
				$block,
				array(
					'handle' => '{{PROJECT_TEXT_DOMAIN}}-' . str_replace( 'core/', '', $block ),
					'src'    => $source['src'],
					'path'   => $source['path'],
					'ver'    => $source['ver'],
				)
			);
		}
	}
);
