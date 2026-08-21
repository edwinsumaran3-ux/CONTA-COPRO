import React from 'react';
import { Card } from '@fluentui/react-components';

export const DeclaracionMensual: React.FC = () => {
    return (
        <div style={{ padding: '24px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <Card style={{ padding: '20px' }}>
                <h2 style={{ margin: '0 0 10px 0' }}>Declaraciones Tributarias y F300 / Retenciones (Colombia)</h2>
                <p style={{ margin: 0 }}>Consolidación de impuestos nacionales y distritales conforme a la normativa DIAN 2026.</p>
            </Card>
        </div>
    );
};
export default DeclaracionMensual;
