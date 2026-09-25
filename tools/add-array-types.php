<?php
/**
 * Add `array<...>` value types to parameters PHPStan calls untyped.
 *
 * Narrower than tools/add-types.php: it never touches a signature, only the
 * docblock above it. There is no rebuild of code, so the failure mode that
 * corrupted five files twice cannot happen here -- but it still verifies each
 * file with `php -l` after writing, because the one thing those two attempts
 * taught is that a rewrite should check its own work.
 *
 * The type is `array<string, mixed>` for parameters and `array<int, mixed>` for
 * return values, which is true of every function here: they are WordPress
 * filter and action payloads, and inventing a specific shape would be a claim
 * the code does not make.
 *
 * Run from the project root, then delete this file.
 */

$files   = $argv;
array_shift( $files );
$added   = 0;
$skipped = array();
$reverted = array();

foreach ( $files as $file ) {
	$original = file_get_contents( $file );
	$lines    = explode( "\n", $original );
	$out      = array();

	foreach ( $lines as $index => $line ) {
		if ( ! preg_match( '/^\s*function\s+([a-z_][a-z0-9_]*)\s*\(\s*(.*)$/', $line, $m ) ) {
			$out[] = $line;
			continue;
		}

		$name = $m[1];

		// Walk back to the docblock's closing line.
		$close = null;
		for ( $j = count( $out ) - 1; $j >= 0 && $j > count( $out ) - 20; $j-- ) {
			if ( false !== strpos( $out[ $j ], '*/' ) ) {
				$close = $j;
				break;
			}
			if ( '' !== trim( $out[ $j ] ) && false === strpos( $out[ $j ], '*' ) ) {
				break;
			}
		}
		if ( null === $close ) {
			$skipped[] = $name;
			$out[]     = $line;
			continue;
		}

		// What does the docblock already declare?
		$doc     = implode( "\n", array_slice( $out, max( 0, $close - 20 ), 20 ) );
		$has_ret = false !== strpos( $doc, '@return' );
		$has_arg = false !== strpos( $doc, '@param' );
		$is_void = false !== strpos( $doc, '@return void' );

		// Is this one of the functions PHPStan flagged? Only touch a signature
		// whose parameters or return are bare `array`.
		$sig_tail = '';
		for ( $k = $index; $k < min( count( $lines ), $index + 12 ); $k++ ) {
			$sig_tail .= $lines[ $k ];
			if ( false !== strpos( $lines[ $k ], '{' ) || false !== strpos( $lines[ $k ], ';' ) ) {
				break;
			}
		}
		$has_array_param = (bool) preg_match( '/(^|[\s(])array\s+\$/', $sig_tail );
		$has_array_ret   = (bool) preg_match( '/\)\s*:\s*array\s*\{/', $sig_tail );

		if ( ! $has_array_param && ! $has_array_ret ) {
			$out[] = $line;
			continue;
		}

		// Insert before the `*/`.
		$insert = array();
		if ( $has_array_param && ! $has_arg ) {
			$insert[] = ' * @param array<string, mixed> $args Untyped WordPress payload.';
		}
		if ( $has_array_ret && ! $has_ret ) {
			$insert[] = ' * @return array<int, mixed>';
		}
		if ( ! $insert ) {
			$out[] = $line;
			continue;
		}

		array_splice( $out, $close, 0, $insert );
		$out[] = $line;
		$added += count( $insert );
	}

	$result = implode( "\n", $out );
	file_put_contents( $file, $result );

	exec( 'php -l ' . escapeshellarg( $file ) . ' 2>&1', $lint_out, $status );
	if ( 0 !== $status ) {
		file_put_contents( $file, $original );
		$reverted[] = $file;
	}
}

echo "  {$added} docblock line(s) added\n";
if ( $skipped ) {
	echo '  no docblock, left alone: ' . implode( ', ', array_slice( $skipped, 0, 6 ) ) . "\n";
}
if ( $reverted ) {
	echo '  REVERTED (did not parse): ' . implode( ', ', $reverted ) . "\n";
}
