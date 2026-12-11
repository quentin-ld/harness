<?php
/**
 * Title: Réassurance
 * Slug: {{PROJECT_TEXT_DOMAIN}}/reassurance
 * Categories: featured
 * Description: Trois arguments, le même style partout, un texte par page.
 *
 * Pattern overrides : chaque bloc de texte porte un nom (metadata.name) et une
 * liaison core/pattern-overrides. Basculez le motif en « synchronisé » dans
 * l’éditeur au premier usage : le style reste celui du motif, le texte devient
 * modifiable page par page. WordPress ne permet pas à un fichier de motif de
 * thème de se déclarer synchronisé lui-même — la liaison, elle, est prête.
 *
 * @package {{PROJECT_SLUG}}
 */

?>
<!-- wp:group {"tagName":"section","layout":{"type":"constrained"},"style":{"spacing":{"padding":{"top":"var:preset|spacing|70","bottom":"var:preset|spacing|70"}}}} -->
<section class="wp-block-group" style="padding-top:var(--wp--preset--spacing--70);padding-bottom:var(--wp--preset--spacing--70)"><!-- wp:heading {"textAlign":"center","level":2,"metadata":{"name":"reassuranceTitle","bindings":{"content":{"source":"core/pattern-overrides"}}}} -->
<h2 class="wp-block-heading has-text-align-center"><?php echo esc_html( __( 'Pourquoi nous faire confiance', '{{PROJECT_TEXT_DOMAIN}}' ) ); ?></h2>
<!-- /wp:heading -->

<!-- wp:group {"layout":{"type":"flex","flexWrap":"wrap","justifyContent":"space-between"},"style":{"spacing":{"blockGap":{"top":"var:preset|spacing|50","left":"var:preset|spacing|50"}}}} -->
<div class="wp-block-group"><!-- wp:group {"style":{"spacing":{"blockGap":"var:preset|spacing|30"}},"layout":{"type":"constrained"}} -->
<div class="wp-block-group"><!-- wp:heading {"level":3,"metadata":{"name":"reassuranceOneTitle","bindings":{"content":{"source":"core/pattern-overrides"}}}} -->
<h3 class="wp-block-heading"><?php echo esc_html( __( 'Sur mesure', '{{PROJECT_TEXT_DOMAIN}}' ) ); ?></h3>
<!-- /wp:heading -->

<!-- wp:paragraph {"metadata":{"name":"reassuranceOneText","bindings":{"content":{"source":"core/pattern-overrides"}}}} -->
<p><?php echo esc_html( __( 'Un thème pensé pour votre contenu, pas l’inverse.', '{{PROJECT_TEXT_DOMAIN}}' ) ); ?></p>
<!-- /wp:paragraph --></div>
<!-- /wp:group -->

<!-- wp:group {"style":{"spacing":{"blockGap":"var:preset|spacing|30"}},"layout":{"type":"constrained"}} -->
<div class="wp-block-group"><!-- wp:heading {"level":3,"metadata":{"name":"reassuranceTwoTitle","bindings":{"content":{"source":"core/pattern-overrides"}}}} -->
<h3 class="wp-block-heading"><?php echo esc_html( __( 'Rapide', '{{PROJECT_TEXT_DOMAIN}}' ) ); ?></h3>
<!-- /wp:heading -->

<!-- wp:paragraph {"metadata":{"name":"reassuranceTwoText","bindings":{"content":{"source":"core/pattern-overrides"}}}} -->
<p><?php echo esc_html( __( 'Pas de JavaScript, des styles minifiés : la page reste légère.', '{{PROJECT_TEXT_DOMAIN}}' ) ); ?></p>
<!-- /wp:paragraph --></div>
<!-- /wp:group -->

<!-- wp:group {"style":{"spacing":{"blockGap":"var:preset|spacing|30"}},"layout":{"type":"constrained"}} -->
<div class="wp-block-group"><!-- wp:heading {"level":3,"metadata":{"name":"reassuranceThreeTitle","bindings":{"content":{"source":"core/pattern-overrides"}}}} -->
<h3 class="wp-block-heading"><?php echo esc_html( __( 'Durable', '{{PROJECT_TEXT_DOMAIN}}' ) ); ?></h3>
<!-- /wp:heading -->

<!-- wp:paragraph {"metadata":{"name":"reassuranceThreeText","bindings":{"content":{"source":"core/pattern-overrides"}}}} -->
<p><?php echo esc_html( __( 'Du WordPress natif : aucune dépendance à entretenir.', '{{PROJECT_TEXT_DOMAIN}}' ) ); ?></p>
<!-- /wp:paragraph --></div>
<!-- /wp:group --></div>
<!-- /wp:group --></section>
<!-- /wp:group -->
