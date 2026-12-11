<?php
/**
 * Title: Hero
 * Slug: {{PROJECT_TEXT_DOMAIN}}/hero
 * Categories: featured
 * Description: Une section d’ouverture : titre, texte et deux boutons.
 *
 * @package {{PROJECT_SLUG}}
 */

?>
<!-- wp:group {"tagName":"section","layout":{"type":"constrained"},"style":{"spacing":{"padding":{"top":"var:preset|spacing|80","bottom":"var:preset|spacing|80"}},"color":{"background":"var:preset|color|surface"}}} -->
<section class="wp-block-group has-background" style="background-color:var(--wp--preset--color--surface);padding-top:var(--wp--preset--spacing--80);padding-bottom:var(--wp--preset--spacing--80)"><!-- wp:heading {"textAlign":"center","level":1} -->
<h1 class="wp-block-heading has-text-align-center"><?php echo esc_html( __( 'Votre histoire commence ici', '{{PROJECT_TEXT_DOMAIN}}' ) ); ?></h1>
<!-- /wp:heading -->

<!-- wp:paragraph {"align":"center","fontSize":"large"} -->
<p class="has-text-align-center has-large-font-size"><?php echo esc_html( __( 'Un bloc d’ouverture pour la page d’accueil : remplacez ce texte, tout le reste suit le design du thème.', '{{PROJECT_TEXT_DOMAIN}}' ) ); ?></p>
<!-- /wp:paragraph -->

<!-- wp:buttons {"layout":{"type":"flex","justifyContent":"center"}} -->
<div class="wp-block-buttons"><!-- wp:button {"backgroundColor":"primary","textColor":"background"} -->
<div class="wp-block-button"><a class="wp-block-button__link has-background-color has-primary-background-color has-text-color has-background wp-element-button"><?php echo esc_html( __( 'Commencer', '{{PROJECT_TEXT_DOMAIN}}' ) ); ?></a></div>
<!-- /wp:button -->

<!-- wp:button {"className":"is-style-outline"} -->
<div class="wp-block-button is-style-outline"><a class="wp-block-button__link wp-element-button"><?php echo esc_html( __( 'En savoir plus', '{{PROJECT_TEXT_DOMAIN}}' ) ); ?></a></div>
<!-- /wp:button --></div>
<!-- /wp:buttons --></section>
<!-- /wp:group -->
