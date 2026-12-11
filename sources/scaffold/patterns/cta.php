<?php
/**
 * Title: Appel à l’action
 * Slug: {{PROJECT_TEXT_DOMAIN}}/cta
 * Categories: featured
 * Description: Un appel à l’action : titre, texte et bouton.
 *
 * @package {{PROJECT_SLUG}}
 */

?>
<!-- wp:group {"tagName":"section","layout":{"type":"constrained"},"style":{"spacing":{"padding":{"top":"var:preset|spacing|70","bottom":"var:preset|spacing|70"}},"color":{"background":"var:preset|color|primary","text":"var:preset|color|background"}}} -->
<section class="wp-block-group has-background has-text-color" style="color:var(--wp--preset--color--background);background-color:var(--wp--preset--color--primary);padding-top:var(--wp--preset--spacing--70);padding-bottom:var(--wp--preset--spacing--70)"><!-- wp:heading {"textAlign":"center","level":2} -->
<h2 class="wp-block-heading has-text-align-center"><?php echo esc_html( __( 'Prêt à franchir le pas ?', '{{PROJECT_TEXT_DOMAIN}}' ) ); ?></h2>
<!-- /wp:heading -->

<!-- wp:paragraph {"align":"center"} -->
<p class="has-text-align-center"><?php echo esc_html( __( 'Dites-nous ce que vous voulez construire ; on s’occupe du reste.', '{{PROJECT_TEXT_DOMAIN}}' ) ); ?></p>
<!-- /wp:paragraph -->

<!-- wp:buttons {"layout":{"type":"flex","justifyContent":"center"}} -->
<div class="wp-block-buttons"><!-- wp:button {"backgroundColor":"background","textColor":"primary"} -->
<div class="wp-block-button"><a class="wp-block-button__link has-primary-color has-background-background-color has-text-color has-background wp-element-button"><?php echo esc_html( __( 'Contactez-nous', '{{PROJECT_TEXT_DOMAIN}}' ) ); ?></a></div>
<!-- /wp:button --></div>
<!-- /wp:buttons --></section>
<!-- /wp:group -->
