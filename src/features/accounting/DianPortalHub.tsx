import React from 'react';
import { Card } from '@fluentui/react-components';

export const DianPortalHub: React.FC = () => {
    return (
        <div style={{ padding: '24px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <Card style={{ padding: '20px' }}>
                <h2 style={{ margin: '0 0 10px 0' }}>Portal DIAN - Facturación Electrónica y Nómina (Colombia)</h2>
                <p style={{ margin: 0 }}>Gestión de documentos electrónicos, validación de adquirientes y conexión con servicios DIAN.</p>
            </Card>
        </div>
    );
};
export default DianPortalHub;
