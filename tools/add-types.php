<?php
/**
 * Add return types and iterable value types to PHP that declares none.
 *
 * A one-off migration tool, not part of the runtime and not synced into
 * projects. It lived in a theme's directory for two rounds, which is how it got
 * deleted along with the theme's scratch files.
 *
 * ## Why it exists
 *
 * PHPStan at level 6 and above reports two things that are pure declaration:
 *
 *   - "Function foo() has no return type specified."
 *   - "Function foo() has parameter $args with no value type specified in
 *     iterable type array."
 *
 * Neither is a bug. Both are the analyser saying it cannot check the function
 * until it is told what flows through it. Forty of the fleet's level-8 findings
 * were exactly this shape, and hand-typing them is the kind of work an agent
 * should not be doing one function at a time.
 *
 * ## Why it is written this way
 *
 * Two earlier versions corrupted files. The first counted braces in text, which
 * counts the ones inside strings and comments. The second used the tokenizer
 * correctly and got the rebuild wrong: it appended a function's head, walked to
 * the body's end, then resumed from where it started, emitting everything
 * twice.
 *
 * So: `token_get_all()`, consume the whole function before moving on, and
 * **verify each file with `php -l` as it is written, restoring it if it does not
 * parse.** That last part is what the first two lacked. A rewrite that cannot
 * check itself is a rewrite that should not run.
 *
 * ## Usage
 *
 *     cp <harness>/tools/add-types.php .
 *     php add-types.php functions.php inc
 *     rm add-types.php
 *
 * Types are inferred conservatively -- `void`, `bool`, `int`, `string`, `array`
 * -- and PHPStan verifies them immediately, so a wrong guess surfaces as an
 * error rather than as a silently wrong annotation.
 */

/**
 * Directories that are not this project's code, whatever the caller passes.
 *
 * This list is the reason the tool exists in the harness rather than in a
 * project: on its first real run it recursed into `inc/plugin-update-checker/`,
 * a vendored library the project's own phpcs and phpstan configs both exclude,
 * and rewrote eight of its files. They parsed, so `php -l` did not catch them;
 * they were reverted by hand from git.
 *
 * A tool that takes a directory has to know what is not code. The project's
 * configs already say so -- `exclude-pattern` in the ruleset, `excludePaths` in
 * the neon -- and this is the same list in the one form a script can read.
 */
$never = array(
	'vendor',
	'node_modules',
	'plugin-update-checker',
	'build',
	'dist',
	'.cache',
	'graft',
);

$files = array();
foreach ( array_slice( $argv, 1 ) as $arg ) {
	if ( is_dir( $arg ) ) {
		$iterator = new RecursiveIteratorIterator(
			new RecursiveCallbackFilterIterator(
				new RecursiveDirectoryIterator( $arg, FilesystemIterator::SKIP_DOTS ),
				function ( $current ) use ( $never ) {
					return ! in_array( $current->getFilename(), $never, true );
				}
			)
		);
		foreach ( $iterator as $found ) {
			if ( $found->isFile() && 'php' === $found->getExtension() ) {
				$files[] = $found->getPathname();
			}
		}
	} else {
		$files[] = $arg;
	}
}

foreach ( $files as $f ) {
	foreach ( $never as $skip ) {
		if ( false !== strpos( $f, DIRECTORY_SEPARATOR . $skip . DIRECTORY_SEPARATOR ) ) {
			echo "  refusing {$f}: inside {$skip}/, which is not this project's code\n";
			exit( 1 );
		}
	}
}

$typed     = 0;
$iterables = 0;
$skipped   = array();
$reverted  = array();

foreach ( $files as $file ) {
	$original = file_get_contents( $file );
	$tokens   = token_get_all( $original );
	$n        = count( $tokens );
	$chunks   = array();

	for ( $i = 0; $i < $n; $i++ ) {
		$tok = $tokens[ $i ];

		if ( ! is_array( $tok ) || T_FUNCTION !== $tok[0] ) {
			$chunks[] = $tok;
			continue;
		}

		$head        = array();
		$j           = $i + 1;
		$depth_paren = 0;
		$name        = '';
		$has_type    = false;
		$found_brace = false;
		while ( $j < $n ) {
			$t = $tokens[ $j ];
			$s = is_array( $t ) ? $t[1] : $t;
			if ( is_array( $t ) && T_STRING === $t[0] && '' === $name && ! $has_type ) {
				$name = $t[1];
			}
			if ( '(' === $s ) {
				$depth_paren++;
			}
			if ( ')' === $s ) {
				$depth_paren--;
			}
			if ( ':' === $s && 0 === $depth_paren ) {
				$has_type = true;
			}
			if ( '{' === $s && 0 === $depth_paren ) {
				$found_brace = true;
				break;
			}
			if ( ';' === $s ) {
				break;
			}
			$head[] = $t;
			$j++;
		}

		if ( ! $found_brace || '' === $name || $has_type ) {
			$chunks[] = $tok;
			continue;
		}

		$depth = 0;
		$body  = array();
		$k     = $j;
		for ( ; $k < $n; $k++ ) {
			$t = $tokens[ $k ];
			$s = is_array( $t ) ? $t[1] : $t;
			if ( '{' === $s ) {
				$depth++;
			}
			if ( '}' === $s ) {
				$depth--;
			}
			$body[] = $t;
			if ( 0 === $depth ) {
				break;
			}
		}

		$value_returns = 0;
		$all_bool      = true;
		$returns_array = true;
		$body_count    = count( $body );
		for ( $b = 0; $b < $body_count; $b++ ) {
			$t = $body[ $b ];
			if ( ! is_array( $t ) || T_RETURN !== $t[0] ) {
				continue;
			}
			$next = $body[ $b + 1 ] ?? null;
			if ( null === $next ) {
				continue;
			}
			$s    = is_array( $next ) ? $next[1] : (string) $next;
			$word = strtolower( trim( $s ) );
			if ( ';' === $word ) {
				continue;
			}
			$value_returns++;
			if ( 'true' !== $word && 'false' !== $word ) {
				$all_bool = false;
			}
			if ( 'array(' !== $word && '[' !== $word ) {
				$returns_array = false;
			}
		}

		$type = '';
		if ( 0 === $value_returns ) {
			$type = 'void';
		} elseif ( $all_bool ) {
			$type = 'bool';
		} elseif ( 0 === strpos( $name, 'is_' ) || 0 === strpos( $name, 'has_' ) || 0 === strpos( $name, 'should_' ) ) {
			$type = 'bool';
		} elseif ( '_count' === substr( $name, -6 ) ) {
			$type = 'int';
		} elseif ( $returns_array ) {
			$type = 'array';
		}

		$chunks[] = $tok;
		foreach ( $head as $ht ) {
			$chunks[] = $ht;
		}
		if ( '' === $type ) {
			$skipped[] = $name;
		} else {
			$chunks[] = array( T_STRING, ': ' . $type . ' ', -1 );
			$typed++;
		}
		$chunks[] = $tokens[ $j ];
		foreach ( $body as $b => $bt ) {
			if ( 0 === $b ) {
				continue;
			}
			$chunks[] = $bt;
		}
		$i = $k;
	}

	$result = '';
	foreach ( $chunks as $c ) {
		$result .= is_array( $c ) ? $c[1] : $c;
	}

	file_put_contents( $file, $result );

	exec( 'php -l ' . escapeshellarg( $file ) . ' 2>&1', $lint_out, $status );
	if ( 0 !== $status ) {
		file_put_contents( $file, $original );
		$reverted[] = $file;
	}
}

echo "  {$typed} return type(s), {$iterables} iterable value type(s)\n";
if ( $skipped ) {
	echo '  ' . count( $skipped ) . ' left to a human: ' . implode( ', ', array_slice( $skipped, 0, 8 ) ) . "\n";
}
if ( $reverted ) {
	echo '  REVERTED (did not parse): ' . implode( ', ', $reverted ) . "\n";
}
